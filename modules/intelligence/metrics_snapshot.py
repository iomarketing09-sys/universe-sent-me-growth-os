#!/usr/bin/env python3
"""
Metrics Snapshot System (E0/E24/E72) para Growth OS

Captura métricas de Meta Insights en ventanas específicas:
- E0: Al publicar (baseline)
- E24: 24 horas después
- E72: 72 horas después

Funciona con métricas disponibles en Graph v26.0:
- Public counts (reactions, comments, shares) - siempre disponibles
- Post insights vigentes (post_reactions_by_type_total, post_clicks, post_video_views)
- Page insights vigentes (page_post_engagements, page_views_total, etc.)

Alcance e impresiones por publicación ya no existen en la API: se registran en
``unavailable_metrics`` en lugar de guardar ceros que parezcan datos reales.
"""

import csv

from modules.identity.config import resolve_config_path
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import time
import uuid
import requests
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from enum import Enum
from zoneinfo import ZoneInfo


class SnapshotWindow(str, Enum):
    E0 = "E0"
    E24 = "E24"
    E72 = "E72"


class SnapshotStatus(str, Enum):
    PENDING = "Pending"
    CAPTURED = "Captured"
    FAILED = "Failed"
    SKIPPED = "Skipped"
    NO_DATA = "No_Data"  # Métricas disponibles pero sin datos


GRAPH_API_VERSION = "v26.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

# Métricas de post vigentes en Graph v26.0. Las de alcance e impresiones por
# publicación (post_impressions, post_impressions_unique, post_engaged_users)
# fueron retiradas y la API las rechaza como "no es una métrica válida".
FACEBOOK_POST_INSIGHT_METRICS = [
    ('post_reactions_by_type_total', 'lifetime'),
    ('post_clicks', 'lifetime'),
    ('post_video_views', 'lifetime'),
    ('post_video_views_organic', 'lifetime'),
    ('post_video_avg_time_watched', 'lifetime'),
    ('post_video_view_time', 'lifetime'),
    ('post_video_complete_views_organic', 'lifetime'),
    ('post_video_length', 'lifetime'),
]

# Métricas de página vigentes en v26.0. Son de página completa, no por post.
FACEBOOK_PAGE_INSIGHT_METRICS = [
    'page_post_engagements',
    'page_daily_follows',
    'page_views_total',
    'page_video_views',
    'page_actions_post_reactions_total',
]

RETIRED_METRICS = {
    'post_impressions',
    'post_impressions_unique',
    'post_engaged_users',
    'page_impressions',
    'page_impressions_unique',
    'page_engaged_users',
}


_INT_FIELDS = {
    'reactions', 'comments', 'shares',
    'reaction_like', 'reaction_love', 'reaction_wow', 'reaction_haha',
    'reaction_sorry', 'reaction_anger', 'reaction_care',
    'reach', 'impressions', 'views', 'saved', 'total_interactions',
    'engaged_users', 'clicks', 'video_views', 'video_watch_time',
    'video_views_organic', 'video_view_time', 'video_complete_views',
    'video_length',
    'page_impressions', 'page_reach', 'page_engaged_users',
    'attempts',
}


def _to_int(value: Any) -> int:
    """Coacciona enteros de Meta (int, str, dict de valores) sin romper el snapshot."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return 0
        try:
            return int(float(text))
        except ValueError:
            return 0
    if isinstance(value, dict):
        for key in ('value', 'total_count', 'count'):
            if key in value:
                return _to_int(value[key])
    return 0


@dataclass
class MetricsSnapshot:
    snapshot_id: str = ""
    publication_id: str = ""
    tenant_id: str = ""
    platform: str = ""
    
    window: str = SnapshotWindow.E0.value
    target_at_utc: str = ""
    captured_at_utc: str = ""
    
    # Public counts (siempre disponibles)
    reactions: int = 0
    comments: int = 0
    shares: int = 0
    
    # Reactions breakdown
    reaction_like: int = 0
    reaction_love: int = 0
    reaction_wow: int = 0
    reaction_haha: int = 0
    reaction_sorry: int = 0
    reaction_anger: int = 0
    reaction_care: int = 0
    
    # Post insights (cuando disponibles)
    reach: int = 0
    impressions: int = 0
    views: int = 0
    saved: int = 0
    total_interactions: int = 0
    engaged_users: int = 0
    clicks: int = 0
    video_views: int = 0
    video_watch_time: int = 0  # promedio visto por reproducción, en milisegundos
    video_views_organic: int = 0
    video_view_time: int = 0  # tiempo total visto, en milisegundos
    video_complete_views: int = 0  # reproducciones completas orgánicas
    video_length: int = 0  # duración reportada por Meta, en milisegundos
    
    # Page insights (cuando disponibles)
    page_impressions: int = 0
    page_reach: int = 0
    page_engaged_users: int = 0
    
    # Estado
    status: str = SnapshotStatus.PENDING.value
    error: str = ""
    unavailable_metrics: str = ""
    insights_available: bool = False
    attempts: int = 0
    
    # Metadata
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec='seconds'))
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def video_completion_rate(self) -> Optional[float]:
        """Proporción de reproducciones orgánicas que llegaron al final.

        Meta entrega ``post_video_complete_views_organic`` como conteo, no como
        porcentaje. Se usa el denominador orgánico cuando existe y, si no, el
        total de reproducciones. Un video sin reproducciones devuelve ``None``
        para no confundir ausencia de datos con 0%.
        """
        views = self.video_views_organic or self.video_views
        if views <= 0:
            return None
        return self.video_complete_views / views

    @property
    def video_average_watch_share(self) -> Optional[float]:
        """Duración media vista como proporción de la duración del video."""
        if self.video_length <= 0 or self.video_watch_time < 0:
            return None
        return self.video_watch_time / self.video_length
    
    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'MetricsSnapshot':
        valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in d.items() if k in valid_fields}
        for name in _INT_FIELDS:
            if name in filtered:
                filtered[name] = _to_int(filtered[name])
        if 'insights_available' in filtered:
            filtered['insights_available'] = str(filtered['insights_available']).strip().lower() in {'true', '1', 'yes'}
        return cls(**filtered)


SNAPSHOT_LOG_FIELDS = [
    'snapshot_id', 'publication_id', 'tenant_id', 'platform',
    'window', 'target_at_utc', 'captured_at_utc',
    'reactions', 'comments', 'shares',
    'reaction_like', 'reaction_love', 'reaction_wow', 'reaction_haha',
    'reaction_sorry', 'reaction_anger', 'reaction_care',
    'reach', 'impressions', 'views', 'saved', 'total_interactions',
    'engaged_users', 'clicks', 'video_views', 'video_watch_time',
    'video_views_organic', 'video_view_time', 'video_complete_views',
    'video_length',
    'page_impressions', 'page_reach', 'page_engaged_users',
    'status', 'error', 'unavailable_metrics', 'insights_available',
    'created_at', 'attempts'
]

LEGACY_SNAPSHOT_FIELDS = [
    'captured_at', 'post_id', 'created_time', 'hours_alive', 'snapshot_window',
    'character', 'reactions', 'comments', 'shares', 'total_interactions',
    'caption_preview', 'permalink',
]

LEGACY_WINDOW_PATTERN = re.compile(r'^E\d+h$')


def get_snapshot_log_path(tenant_id: str) -> Path:
    return Path(f'tenants/{tenant_id}/metrics_snapshot_log.csv')


VALID_WINDOWS = {SnapshotWindow.E0.value, SnapshotWindow.E24.value, SnapshotWindow.E72.value}
VALID_STATUSES = {status.value for status in SnapshotStatus}


def _is_valid_window(window: str) -> bool:
    """Acepta ventanas oficiales y ventanas legacy tipo ``E48h``."""
    value = (window or '').strip()
    return (
        value in VALID_WINDOWS
        or value in {'LIFETIME', 'LIFETIME_BACKFILL'}
        or bool(LEGACY_WINDOW_PATTERN.fullmatch(value))
    )


def _read_ledger_rows(path: Path) -> List[Dict[str, str]]:
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def _ledger_has_foreign_rows(rows: List[Dict[str, str]]) -> bool:
    for row in rows:
        if not _is_valid_window(row.get('window', '')):
            return True
        if row.get('status') not in VALID_STATUSES:
            return True
    return False


def load_snapshot_log(tenant_id: str) -> List[MetricsSnapshot]:
    log_path = get_snapshot_log_path(tenant_id)
    if not log_path.exists():
        return []

    raw_rows = _read_ledger_rows(log_path)
    if _ledger_has_foreign_rows(raw_rows):
        print(
            f"Warning: {log_path} tiene filas con esquema ajeno; "
            "se ignoran y se conservarán en un respaldo al escribir."
        )
        return []

    snapshots = []
    for row in raw_rows:
        try:
            snap = MetricsSnapshot.from_dict(row)
            snapshots.append(snap)
        except Exception as e:
            print(f"Warning: Error loading snapshot row: {e}")
    return snapshots


def _parse_snapshot_datetime(value: str) -> Optional[datetime]:
    text = str(value or '').strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        try:
            parsed = datetime.strptime(text, '%Y-%m-%dT%H:%M:%S%z')
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _legacy_snapshot_id(tenant_id: str, row: Dict[str, str]) -> str:
    key = '|'.join([
        tenant_id,
        row.get('post_id', ''),
        row.get('created_time', ''),
        row.get('captured_at', ''),
    ])
    return f"SNAP-{hashlib.sha1(key.encode('utf-8')).hexdigest()[:12].upper()}"


def _legacy_row_to_snapshot(tenant_id: str, row: List[str]) -> MetricsSnapshot:
    data = dict(zip(LEGACY_SNAPSHOT_FIELDS, row[:len(LEGACY_SNAPSHOT_FIELDS)]))
    created = _parse_snapshot_datetime(data.get('created_time', ''))
    captured = _parse_snapshot_datetime(data.get('captured_at', ''))
    try:
        hours_alive = float(data.get('hours_alive') or 0)
    except ValueError:
        hours_alive = 0.0

    target = captured
    if created is not None:
        target = created + timedelta(hours=hours_alive)

    reactions = _to_int(data.get('reactions'))
    comments = _to_int(data.get('comments'))
    shares = _to_int(data.get('shares'))
    total_interactions = _to_int(data.get('total_interactions'))
    if total_interactions == 0 and (reactions or comments or shares):
        total_interactions = reactions + comments + shares

    captured_iso = captured.isoformat(timespec='seconds') if captured else data.get('captured_at', '')
    target_iso = target.isoformat(timespec='seconds') if target else captured_iso

    return MetricsSnapshot(
        snapshot_id=_legacy_snapshot_id(tenant_id, data),
        publication_id=data.get('post_id', ''),
        tenant_id=tenant_id,
        platform='Facebook',
        window=data.get('snapshot_window') or SnapshotWindow.E0.value,
        target_at_utc=target_iso,
        captured_at_utc=captured_iso,
        reactions=reactions,
        comments=comments,
        shares=shares,
        total_interactions=total_interactions,
        status=SnapshotStatus.CAPTURED.value,
        insights_available=False,
        created_at=captured_iso,
    )


def normalize_snapshot_log(tenant_id: str, backup: bool = True) -> Dict[str, Any]:
    """Migra filas legacy/parciales al esquema canónico actual.

    El log histórico de ``universe`` mezcló el esquema compacto de
    ``capture_metrics.py`` con el esquema de ``MetricsSnapshot``. Esta función
    conserva ambas fuentes, crea IDs deterministas para las filas legacy y
    reescribe el archivo de forma idempotente.
    """
    log_path = get_snapshot_log_path(tenant_id)
    if not log_path.exists():
        return {'changed': 0, 'canonical': 0, 'legacy': 0, 'skipped': 0, 'backup': ''}

    real_path = log_path.resolve()
    with real_path.open('r', encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f))

    if not rows:
        return {'changed': 0, 'canonical': 0, 'legacy': 0, 'skipped': 0, 'backup': ''}

    header = rows[0]
    data_rows = [row for row in rows[1:] if any(cell.strip() for cell in row)]
    already_canonical = (
        header == SNAPSHOT_LOG_FIELDS
        and all(len(row) == len(header) for row in data_rows)
    )
    if already_canonical:
        return {'changed': 0, 'canonical': len(data_rows), 'legacy': 0, 'skipped': 0, 'backup': ''}

    canonical_count = 0
    legacy_count = 0
    skipped = 0
    snapshots: Dict[str, MetricsSnapshot] = {}

    for row in data_rows:
        try:
            if len(row) == len(LEGACY_SNAPSHOT_FIELDS) and not (
                header == SNAPSHOT_LOG_FIELDS and len(header) == len(row)
            ):
                snap = _legacy_row_to_snapshot(tenant_id, row)
                legacy_count += 1
            elif len(row) == len(header) and 'snapshot_id' in header and 'publication_id' in header:
                snap = MetricsSnapshot.from_dict(dict(zip(header, row)))
                canonical_count += 1
            else:
                skipped += 1
                continue
        except Exception:
            skipped += 1
            continue

        if not snap.snapshot_id:
            snap.snapshot_id = f"SNAP-{uuid.uuid4().hex[:12].upper()}"
        snapshots[snap.snapshot_id] = snap

    ordered = sorted(
        snapshots.values(),
        key=lambda snap: (snap.captured_at_utc, snap.snapshot_id),
    )

    backup_path = ''
    if backup:
        suffix = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        target = real_path.with_name(f'{real_path.stem}.pre-normalize-{suffix}.csv.bak')
        shutil.copy2(real_path, target)
        backup_path = str(target)

    temp_path = real_path.with_name(f'.{real_path.name}.normalize.tmp')
    with temp_path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=SNAPSHOT_LOG_FIELDS, lineterminator='\n')
        writer.writeheader()
        for snap in ordered:
            writer.writerow(snap.to_dict())
    os.replace(temp_path, real_path)

    loaded = load_snapshot_log(tenant_id)
    if len(loaded) != len(ordered):
        raise RuntimeError(
            f'Normalización incompleta: se esperaban {len(ordered)} filas y se cargaron {len(loaded)}'
        )

    return {
        'changed': len(ordered),
        'canonical': canonical_count,
        'legacy': legacy_count,
        'skipped': skipped,
        'backup': backup_path,
    }


def backfill_total_interactions(
    tenant_id: str,
    backup: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Rellena ``total_interactions`` desde sus componentes públicos.

    Solo modifica filas ``Captured`` de Facebook donde el total está en cero
    pero reacciones, comentarios o shares sí tienen actividad. No toca filas
    de otras plataformas, filas sin componentes ni totales ya calculados.
    """
    log_path = get_snapshot_log_path(tenant_id)
    if not log_path.exists():
        return {'changed': 0, 'scanned': 0, 'backup': '', 'dry_run': dry_run}

    real_path = log_path.resolve()
    with real_path.open('r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    required = {'platform', 'status', 'reactions', 'comments', 'shares', 'total_interactions'}
    missing = required - set(fieldnames)
    if missing:
        raise ValueError(f'Ledger sin columnas requeridas: {sorted(missing)}')

    changed = 0
    for row in rows:
        if (row.get('platform') or '').strip().lower() != 'facebook':
            continue
        if (row.get('status') or '').strip() != SnapshotStatus.CAPTURED.value:
            continue
        if _to_int(row.get('total_interactions')) != 0:
            continue
        derived = sum(
            _to_int(row.get(name)) for name in ('reactions', 'comments', 'shares')
        )
        if derived <= 0:
            continue
        row['total_interactions'] = str(derived)
        changed += 1

    backup_path = ''
    if changed and not dry_run:
        if backup:
            suffix = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
            target = real_path.with_name(
                f'{real_path.stem}.pre-total-interactions-{suffix}.csv.bak'
            )
            shutil.copy2(real_path, target)
            backup_path = str(target)

        temp_path = real_path.with_name(f'.{real_path.name}.total-interactions.tmp')
        with temp_path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp_path, real_path)

    return {
        'changed': changed,
        'scanned': len(rows),
        'backup': backup_path,
        'dry_run': dry_run,
    }


def save_snapshot_log(tenant_id: str, snapshots: List[MetricsSnapshot]) -> None:
    log_path = get_snapshot_log_path(tenant_id)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    real_path = log_path.resolve()

    if log_path.exists() and _ledger_has_foreign_rows(_read_ledger_rows(log_path)):
        backup = real_path.with_name(
            f"{real_path.stem}.legacy-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.csv.bak"
        )
        shutil.copy2(real_path, backup)
        print(f"Warning: ledger incompatible respaldado en {backup}")

    existing_mode = stat.S_IMODE(real_path.stat().st_mode) if real_path.exists() else None
    fd, temp_name = tempfile.mkstemp(
        prefix=f'.{real_path.name}.', suffix='.tmp', dir=str(real_path.parent)
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=SNAPSHOT_LOG_FIELDS, lineterminator='\n')
            writer.writeheader()
            for snap in snapshots:
                writer.writerow(snap.to_dict())
            f.flush()
            os.fsync(f.fileno())
        if existing_mode is not None:
            os.chmod(temp_path, existing_mode)
        os.replace(temp_path, real_path)
    except BaseException:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _dedupe_rank(snapshot: MetricsSnapshot):
    """Prefiere la captura válida con mayor evidencia, no solo la más temprana.

    Las capturas duplicadas pueden diferir porque Meta respondió primero con
    contadores vacíos y después con métricas reales. Se prioriza el estado,
    luego la disponibilidad/cobertura de insights y finalmente los contadores
    observados. La hora más temprana solo desempata capturas equivalentes.
    """
    status_rank = {
        SnapshotStatus.CAPTURED.value: 0,
        SnapshotStatus.NO_DATA.value: 1,
        SnapshotStatus.FAILED.value: 2,
        SnapshotStatus.PENDING.value: 3,
    }.get(snapshot.status, 4)
    unavailable = {
        item.strip() for item in (snapshot.unavailable_metrics or '').split(',')
        if item.strip()
    }
    metric_fields = (
        'reactions', 'comments', 'shares', 'reaction_like', 'reaction_love',
        'reaction_wow', 'reaction_haha', 'reaction_sorry', 'reaction_anger',
        'reaction_care', 'reach', 'impressions', 'views', 'saved',
        'total_interactions', 'engaged_users', 'clicks', 'video_views',
        'video_watch_time', 'video_views_organic', 'video_view_time',
        'video_complete_views', 'video_length',
    )
    values = [max(0, _to_int(getattr(snapshot, field, 0))) for field in metric_fields]
    nonzero_metrics = sum(value > 0 for value in values)
    observed_total = sum(values)
    captured = _parse_snapshot_datetime(snapshot.captured_at_utc)
    captured_key = captured or datetime.max.replace(tzinfo=timezone.utc)
    return (
        status_rank,
        not snapshot.insights_available,
        len(unavailable),
        -nonzero_metrics,
        -observed_total,
        captured_key,
        snapshot.snapshot_id,
    )


def dedupe_snapshot_log(
    tenant_id: str,
    backup: bool = True,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Conserva una sola fila por ``platform + publication_id + window``.

    El ledger histórico acumuló recapturas de la misma ventana porque el
    script anterior recalculaba ``target_at_utc`` en cada pasada. La fila
    canónica es la primera captura válida: se prefieren ``Captured`` sobre
    ``No_Data``/``Failed``/``Pending`` y, a igualdad de estado, la captura más
    antigua. Las filas sin ``publication_id`` se dejan intactas porque no se
    pueden atribuir con seguridad.
    """
    log_path = get_snapshot_log_path(tenant_id)
    if not log_path.exists():
        return {'changed': 0, 'kept': 0, 'removed': 0, 'groups': 0, 'backup': ''}

    snapshots = load_snapshot_log(tenant_id)
    groups: Dict[tuple, List[MetricsSnapshot]] = {}
    kept: List[MetricsSnapshot] = []

    for snapshot in snapshots:
        publication_id = (snapshot.publication_id or '').strip()
        window = (snapshot.window or '').strip()
        if not publication_id or not window:
            kept.append(snapshot)
            continue
        key = ((snapshot.platform or '').strip(), publication_id, window)
        groups.setdefault(key, []).append(snapshot)

    removed = 0
    for group in groups.values():
        group.sort(key=_dedupe_rank)
        kept.append(group[0])
        removed += len(group) - 1

    kept.sort(key=lambda snap: (snap.captured_at_utc, snap.snapshot_id))
    if removed == 0:
        return {
            'changed': 0,
            'kept': len(kept),
            'removed': 0,
            'groups': len(groups),
            'backup': '',
        }
    if dry_run:
        return {
            'changed': removed,
            'kept': len(kept),
            'removed': removed,
            'groups': len(groups),
            'backup': '',
            'dry_run': True,
        }

    real_path = log_path.resolve()
    backup_path = ''
    if backup:
        suffix = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        target = real_path.with_name(f'{real_path.stem}.pre-dedupe-{suffix}.csv.bak')
        shutil.copy2(real_path, target)
        backup_path = str(target)

    temp_path = real_path.with_name(f'.{real_path.name}.dedupe.tmp')
    with temp_path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=SNAPSHOT_LOG_FIELDS, lineterminator='\n')
        writer.writeheader()
        for snap in kept:
            writer.writerow(snap.to_dict())
    os.replace(temp_path, real_path)

    loaded = load_snapshot_log(tenant_id)
    if len(loaded) != len(kept):
        raise RuntimeError(
            f'Deduplicación incompleta: se esperaban {len(kept)} filas y se cargaron {len(loaded)}'
        )

    return {
        'changed': removed,
        'kept': len(kept),
        'removed': removed,
        'groups': len(groups),
        'backup': backup_path,
    }


def upsert_snapshot(tenant_id: str, snapshot: MetricsSnapshot) -> MetricsSnapshot:
    snapshots = load_snapshot_log(tenant_id)
    for i, existing in enumerate(snapshots):
        if existing.snapshot_id == snapshot.snapshot_id:
            snapshots[i] = snapshot
            save_snapshot_log(tenant_id, snapshots)
            return snapshot
    snapshots.append(snapshot)
    save_snapshot_log(tenant_id, snapshots)
    return snapshot


def get_pending_snapshots(tenant_id: str, now: datetime = None) -> List[MetricsSnapshot]:
    if now is None:
        now = datetime.now(timezone.utc)
    
    all_snapshots = load_snapshot_log(tenant_id)
    pending = []
    for snap in all_snapshots:
        retryable_failure = snap.status == SnapshotStatus.FAILED.value and snap.attempts < 3
        if snap.status != SnapshotStatus.PENDING.value and not retryable_failure:
            continue
        try:
            target = datetime.fromisoformat(snap.target_at_utc.replace('Z', '+00:00'))
            if target <= now:
                pending.append(snap)
        except:
            pass
    return pending


# ==============================================================================
# META API HELPERS
# ==============================================================================

def load_tenant_env(tenant_id: str) -> Dict[str, str]:
    """Carga credenciales del tenant y usa el ``.env`` raíz como fallback.

    El tenant puede sobrescribir cualquier valor, pero no está obligado a
    duplicar el token global cuando comparte la misma cuenta de Meta.
    """
    env: Dict[str, str] = {}
    for env_path in (Path('.env'), Path(f'tenants/{tenant_id}/.env')):
        if not env_path.exists():
            continue
        with open(env_path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and '=' in line and not line.startswith('#'):
                    k, v = line.split('=', 1)
                    env[k.replace('export ', '').strip()] = v.strip().strip("'\"")
    return env


def get_page_token(user_token: str, page_id: str) -> Optional[str]:
    url = f'{GRAPH_BASE}/{page_id}?fields=access_token&access_token={user_token}'
    try:
        r = requests.get(url, timeout=30).json()
        return r.get('access_token')
    except:
        return None


def get_ig_id(user_token: str, page_id: str) -> Optional[str]:
    url = f'{GRAPH_BASE}/{page_id}?fields=instagram_business_account&access_token={user_token}'
    try:
        r = requests.get(url, timeout=30).json()
        return r.get('instagram_business_account', {}).get('id')
    except:
        return None


def api_get(page_token: str, endpoint: str, params: Dict = None) -> Dict:
    """Helper para GET a Graph API - always returns dict"""
    params = params or {}
    params['access_token'] = page_token
    try:
        r = requests.get(f'{GRAPH_BASE}/{endpoint}', params=params, timeout=30)
        if r.status_code >= 400:
            try:
                err_data = r.json()
                api_error = err_data.get('error', {})
                return {
                    'error': api_error.get('message', f'HTTP {r.status_code}'),
                    'status': r.status_code,
                    'code': api_error.get('code', ''),
                    'subcode': api_error.get('error_subcode', ''),
                    'type': api_error.get('type', ''),
                }
            except:
                return {'error': f'HTTP {r.status_code}', 'status': r.status_code}
        return r.json()
    except Exception as e:
        return {'error': str(e), 'status': 0}


# ==============================================================================
# SNAPSHOT CREATION
# ==============================================================================

def create_snapshot_for_publication(
    tenant_id: str,
    publication_row: Dict[str, str],
    page_token: str,
    ig_id: str,
    window: str = SnapshotWindow.E0.value
) -> MetricsSnapshot:
    pub_id = (publication_row.get('publication_id') or '').strip()
    platform = publication_row.get('platform', 'Facebook').split('/')[0]
    published = publication_target_utc(publication_row)
    if published is None:
        raise ValueError("La publicación no tiene fecha/hora válida para programar snapshots")

    offsets = {SnapshotWindow.E0.value: 0, SnapshotWindow.E24.value: 24, SnapshotWindow.E72.value: 72}
    if window not in offsets:
        raise ValueError(f"Ventana no soportada: {window}")
    target = published + timedelta(hours=offsets[window])
    
    snapshot = MetricsSnapshot(
        snapshot_id=f"SNAP-{uuid.uuid4().hex[:8].upper()}",
        publication_id=pub_id,
        tenant_id=tenant_id,
        platform=platform,
        window=window,
        target_at_utc=target.isoformat(timespec='seconds'),
        status=SnapshotStatus.PENDING.value
    )
    return snapshot


def _parse_local_datetime(value: Any) -> Optional[datetime]:
    text = str(value or '').strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo("America/Matamoros"))
    return parsed.astimezone(timezone.utc)


def publication_target_utc(publication_row: Dict[str, str]) -> Optional[datetime]:
    """Momento real de publicación de una fila del log.

    Instagram registra ``published_at`` cuando el post ya salió. Facebook se
    programa de forma nativa, así que su hora real es la del slot (date/time).
    """
    platform = (publication_row.get('platform') or '').lower()
    published_at = _parse_local_datetime(publication_row.get('published_at'))

    if 'instagram' in platform and published_at is not None:
        return published_at

    raw_date = str(publication_row.get('date') or '').strip()
    raw_time = str(publication_row.get('time') or '').strip().split('-')[0].strip()
    if raw_date and raw_time:
        slot = _parse_local_datetime(f"{raw_date}T{raw_time}:00")
        if slot is not None:
            return slot
    return published_at


def get_publication_log_path(tenant_id: str) -> Path:
    return Path(f'tenants/{tenant_id}/publication_log_week2.csv')


def load_publication_log(tenant_id: str) -> List[Dict[str, str]]:
    log_path = get_publication_log_path(tenant_id)
    if not log_path.exists():
        return []
    with log_path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def _is_real_meta_id(value: str) -> bool:
    value = (value or '').strip()
    if not value or value.startswith(('mock_', 'pub_')):
        return False
    return any(char.isdigit() for char in value)


def ensure_snapshots_for_publications(
    tenant_id: str,
    since_days: int = 4,
    now: Optional[datetime] = None,
    max_lateness_hours: float = 2.0,
) -> List[MetricsSnapshot]:
    """Crea E0/E24/E72 pendientes únicamente para publicaciones confirmadas.

    Una fila ``scheduled`` no demuestra que Meta haya publicado el objeto.
    Esperar a ``published`` evita capturar IDs de reservas/slots que luego
    pueden cambiar o no llegar a publicarse. Es idempotente por identidad de
    publicación y ventana. Solo mira publicaciones recientes; si una ventana
    venció hace más de ``max_lateness_hours``, se omite para no etiquetar una
    lectura tardía como E0/E24/E72.
    """
    if now is None:
        now = datetime.now(timezone.utc)
    existing = {(snap.publication_id, snap.window) for snap in load_snapshot_log(tenant_id)}
    created: List[MetricsSnapshot] = []

    for row in load_publication_log(tenant_id):
        if (row.get('status') or '').strip().lower() != 'published':
            continue
        pub_id = (row.get('publication_id') or '').strip()
        if not _is_real_meta_id(pub_id):
            continue
        try:
            published = publication_target_utc(row)
        except ValueError:
            continue
        if published is None:
            continue
        if published < now - timedelta(days=since_days):
            continue
        offsets = {
            SnapshotWindow.E0.value: 0,
            SnapshotWindow.E24.value: 24,
            SnapshotWindow.E72.value: 72,
        }
        for window, offset_hours in offsets.items():
            if (pub_id, window) in existing:
                continue
            target = published + timedelta(hours=offset_hours)
            if target < now - timedelta(hours=max_lateness_hours):
                continue
            snapshot = create_snapshot_for_publication(tenant_id, row, '', '', window)
            upsert_snapshot(tenant_id, snapshot)
            existing.add((pub_id, window))
            created.append(snapshot)
    return created


def schedule_all_windows_for_publication(
    tenant_id: str,
    publication_row: Dict[str, str],
    page_token: str,
    ig_id: str
) -> List[MetricsSnapshot]:
    snapshots = []
    for window in [SnapshotWindow.E0, SnapshotWindow.E24, SnapshotWindow.E72]:
        snap = create_snapshot_for_publication(
            tenant_id, publication_row, page_token, ig_id, window.value
        )
        upsert_snapshot(tenant_id, snap)
        snapshots.append(snap)
    return snapshots


# ==============================================================================
# CAPTURE LOGIC
# ==============================================================================

def capture_public_counts(page_token: str, post_id: str) -> Dict[str, int]:
    """Obtiene conteos públicos del post (reactions, comments, shares)"""
    result = api_get(page_token, post_id, {
        'fields': 'reactions.limit(0).summary(true),comments.limit(0).summary(true),shares'
    })
    
    counts = {'reactions': 0, 'comments': 0, 'shares': 0}
    
    if 'error' not in result:
        counts['reactions'] = _to_int(result.get('reactions', {}).get('summary', {}).get('total_count', 0))
        counts['comments'] = _to_int(result.get('comments', {}).get('summary', {}).get('total_count', 0))
        counts['shares'] = _to_int(result.get('shares', {}).get('count', 0))
    
    return counts


def capture_reactions_breakdown(page_token: str, post_id: str) -> Dict[str, int]:
    """Obtiene desglose de reacciones"""
    result = api_get(page_token, f'{post_id}/reactions', {'limit': 0, 'summary': 'true'})
    
    breakdown = {
        'reaction_like': 0, 'reaction_love': 0, 'reaction_wow': 0,
        'reaction_haha': 0, 'reaction_sorry': 0, 'reaction_anger': 0, 'reaction_care': 0
    }
    
    if 'error' not in result:
        for reaction in result.get('data', []):
            rtype = reaction.get('type', '').lower()
            if rtype == 'like':
                breakdown['reaction_like'] = 1
            elif rtype == 'love':
                breakdown['reaction_love'] = 1
            # etc. - simplified
    
    return breakdown


def _classify_insight_error(error: Any) -> str:
    """Clasifica errores Graph API sin confundir objetos inexistentes con permisos."""
    if isinstance(error, dict):
        code = _to_int(error.get('code'))
        subcode = _to_int(error.get('subcode') or error.get('error_subcode'))
        message = error.get('error') or error.get('message') or ''
        # Graph API 100/33 indica objeto inexistente/no disponible/no compatible.
        # El mensaje genérico menciona permisos, pero no demuestra falta de scope.
        if code == 100 and subcode == 33:
            return 'object_unavailable'
        if code == 10:
            return 'access_or_object'
        if code in {200, 299}:
            return 'permission'
    else:
        message = error
    text = str(message or "").lower()
    if "valid insights metric" in text or "métrica válida" in text:
        return "retired"
    if "permission" in text or "permiso" in text or "estadísticas" in text:
        return "permission"
    return "unavailable"


def capture_post_insights(page_token: str, post_id: str) -> Dict[str, Any]:
    """Captura insights de post de Facebook con las métricas vigentes en v26.0.

    Las métricas de alcance e impresiones por publicación ya no existen en la
    API. Se consultan por separado las que siguen vigentes y cada fallo se
    clasifica para no confundir un cero real con un dato no disponible.
    """
    insights: Dict[str, Any] = {}
    unavailable: List[str] = []
    reasons: Dict[str, str] = {}

    for metric, period in FACEBOOK_POST_INSIGHT_METRICS:
        result = api_get(page_token, f'{post_id}/insights', {'metric': metric, 'period': period})
        if isinstance(result, dict) and 'error' in result:
            unavailable.append(metric)
            reasons[metric] = _classify_insight_error(result)
            continue
        data = result.get('data', []) if isinstance(result, dict) else []
        values = data[0].get('values', []) if data else []
        if values:
            insights[metric] = values[0].get('value')
        else:
            unavailable.append(metric)
            reasons[metric] = "no_data"

    if unavailable:
        insights['_unavailable_metrics'] = ','.join(unavailable)
        insights['_unavailable_reasons'] = reasons
    return insights


def capture_page_insights(page_token: str, page_id: str, since: int, until: int) -> Dict[str, Any]:
    """Captura métricas de página vigentes en v26.0.

    Son métricas de la página completa, no de una publicación concreta. No se
    mezclan con los campos por post del snapshot.
    """
    insights: Dict[str, Any] = {}
    unavailable: List[str] = []

    for metric in FACEBOOK_PAGE_INSIGHT_METRICS:
        result = api_get(page_token, f'{page_id}/insights', {
            'metric': metric, 'period': 'day', 'since': since, 'until': until
        })
        if not isinstance(result, dict) or 'error' in result:
            unavailable.append(metric)
            continue
        data = result.get('data', [])
        values = data[0].get('values', []) if data else []
        if values:
            insights[metric] = values[0].get('value')
        else:
            unavailable.append(metric)

    if unavailable:
        insights['_unavailable_metrics'] = ','.join(unavailable)
    return insights


PAGE_METRICS_FIELDS = [
    "date",
    *FACEBOOK_PAGE_INSIGHT_METRICS,
    "unavailable_metrics",
    "captured_at_utc",
]


def get_page_metrics_path(tenant_id: str, base_path: Optional[Path] = None) -> Path:
    root = Path(base_path) if base_path else Path(".")
    return root / "tenants" / tenant_id / "page_metrics_daily.csv"


def load_page_metrics(tenant_id: str, base_path: Optional[Path] = None) -> List[Dict[str, str]]:
    path = get_page_metrics_path(tenant_id, base_path=base_path)
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def save_page_metrics(
    tenant_id: str,
    rows: List[Dict[str, Any]],
    base_path: Optional[Path] = None,
) -> Path:
    """Upsert por fecha de las métricas diarias de la página."""
    path = get_page_metrics_path(tenant_id, base_path=base_path)
    merged = {row.get("date"): dict(row) for row in load_page_metrics(tenant_id, base_path=base_path)}
    captured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for row in rows:
        day = str(row.get("date") or "").strip()
        if not day:
            continue
        merged[day] = {field: row.get(field, "") for field in PAGE_METRICS_FIELDS}
        merged[day]["date"] = day
        merged[day]["captured_at_utc"] = captured_at
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=PAGE_METRICS_FIELDS)
        writer.writeheader()
        for day in sorted(merged):
            writer.writerow(merged[day])
    return path


def capture_page_insights_daily(
    page_token: str,
    page_id: str,
    since: date,
    until: date,
) -> List[Dict[str, Any]]:
    """Una fila por día con las métricas vigentes de la página."""
    by_day: Dict[str, Dict[str, int]] = {}
    unavailable: List[str] = []
    for metric in FACEBOOK_PAGE_INSIGHT_METRICS:
        result = api_get(page_token, f"{page_id}/insights", {
            "metric": metric,
            "period": "day",
            "since": since.isoformat(),
            "until": until.isoformat(),
        })
        if not isinstance(result, dict) or "error" in result:
            unavailable.append(metric)
            continue
        for series in result.get("data") or []:
            for point in series.get("values") or []:
                raw = str(point.get("end_time") or "").strip()
                try:
                    moment = datetime.fromisoformat(raw)
                except ValueError:
                    continue
                day = (moment - timedelta(days=1)).date().isoformat()
                if not day:
                    continue
                value = point.get("value")
                if isinstance(value, dict):
                    value = sum(int(part or 0) for part in value.values())
                by_day.setdefault(day, {})[metric] = int(value or 0)
    rows = []
    for day in sorted(by_day):
        row: Dict[str, Any] = {"date": day}
        for metric in FACEBOOK_PAGE_INSIGHT_METRICS:
            row[metric] = by_day[day].get(metric, 0)
        row["unavailable_metrics"] = ",".join(unavailable)
        rows.append(row)
    return rows


def capture_instagram_insights(page_token: str, ig_media_id: str) -> Dict[str, Any]:
    """Captura métricas de Instagram Media (post/reel) métrica por métrica.

    ``impressions`` y ``engagement`` ya no son válidas para media insights en
    Graph v26; se usa ``views`` y ``total_interactions``. Cada métrica se pide
    por separado para que una métrica retirada no invalide toda la captura.
    """
    insights: Dict[str, Any] = {}
    unavailable = []
    metrics = ['reach', 'views', 'total_interactions', 'saved', 'likes', 'comments', 'shares']
    
    for metric in metrics:
        result = api_get(page_token, f'{ig_media_id}/insights', {'metric': metric})
        if not isinstance(result, dict):
            unavailable.append(metric)
            continue
        if 'error' in result:
            error_msg = str(result.get('error', ''))
            error_code = str(result.get('code', ''))
            if 'permission' in error_msg.lower() or error_code == '10':
                insights['_permission_error'] = 'instagram_manage_insights required (App Review)'
                return insights
            unavailable.append(metric)
            continue
        data = result.get('data', [])
        values = data[0].get('values', []) if data else []
        if values:
            insights[metric] = values[0].get('value')
        else:
            unavailable.append(metric)
    
    if unavailable:
        insights['_unavailable_metrics'] = ','.join(unavailable)
    return insights


def capture_instagram_account_insights(page_token: str, ig_user_id: str) -> Dict[str, Any]:
    """Captura métricas de cuenta Instagram (nivel cuenta)"""
    insights = {}
    metrics = 'follower_count,reach,profile_views'
    result = api_get(page_token, f'{ig_user_id}/insights', {'metric': metrics, 'period': 'day'})
    
    if isinstance(result, dict) and 'error' not in result:
        data = result.get('data', [])
        for item in data:
            metric = item.get('name')
            values = item.get('values', [])
            if values:
                insights[metric] = values[0].get('value')
    elif isinstance(result, dict) and 'error' in result:
        error_msg = result.get('error', {}).get('message', '')
        error_code = result.get('error', {}).get('code', '')
        if 'permission' in error_msg.lower() or '10' in str(error_code):
            insights['_permission_error'] = 'instagram_manage_insights required (App Review)'
        else:
            insights['_error'] = error_msg
    elif isinstance(result, str):
        insights['_error'] = result
        insights['_permission_error'] = 'Unknown error'
    else:
        insights['_error'] = 'Unexpected response type'
    
    return insights


def capture_snapshot(tenant_id: str, snapshot: MetricsSnapshot, 
                     page_token: str, ig_id: str) -> MetricsSnapshot:
    """Ejecuta la captura completa para una snapshot"""
    snapshot.attempts += 1
    snapshot.captured_at_utc = datetime.now(timezone.utc).isoformat(timespec='seconds')
    post_id = snapshot.publication_id
    
    if not post_id:
        snapshot.status = SnapshotStatus.FAILED.value
        snapshot.error = "No publication_id"
        return snapshot
    
    insights_captured = False
    
    try:
        # 1. Public counts (siempre disponibles - Facebook e Instagram)
        counts_result = api_get(page_token, post_id, {
            'fields': 'reactions.limit(0).summary(true),comments.limit(0).summary(true),shares'
        })
        
        if 'error' not in counts_result:
            snapshot.reactions = counts_result.get('reactions', {}).get('summary', {}).get('total_count', 0)
            snapshot.comments = counts_result.get('comments', {}).get('summary', {}).get('total_count', 0)
            snapshot.shares = counts_result.get('shares', {}).get('count', 0)
            snapshot.total_interactions = snapshot.reactions + snapshot.comments + snapshot.shares
        
        # 2. Reactions breakdown
        try:
            reactions_result = api_get(page_token, f'{post_id}/reactions', {'limit': 0, 'summary': 'true'})
            if 'error' not in reactions_result:
                for reaction in reactions_result.get('data', []):
                    rtype = reaction.get('type', '').lower()
                    if rtype == 'like':
                        snapshot.reaction_like += 1
                    elif rtype == 'love':
                        snapshot.reaction_love += 1
                    elif rtype == 'wow':
                        snapshot.reaction_wow += 1
                    elif rtype == 'haha':
                        snapshot.reaction_haha += 1
                    elif rtype == 'sorry':
                        snapshot.reaction_sorry += 1
                    elif rtype == 'anger':
                        snapshot.reaction_anger += 1
                    elif rtype == 'care':
                        snapshot.reaction_care += 1
        except:
            pass
        
        # 3. Post insights (Facebook posts)
        if snapshot.platform.lower() == 'facebook':
            insights = capture_post_insights(page_token, post_id)
            for metric, val in insights.items():
                if metric.startswith('_'):
                    continue
                if metric == 'post_reactions_by_type_total' and isinstance(val, dict):
                    for k, v in val.items():
                        k_lower = k.lower()
                        if 'like' in k_lower:
                            snapshot.reaction_like = _to_int(v)
                        elif 'love' in k_lower:
                            snapshot.reaction_love = _to_int(v)
                        elif 'wow' in k_lower:
                            snapshot.reaction_wow = _to_int(v)
                        elif 'haha' in k_lower:
                            snapshot.reaction_haha = _to_int(v)
                        elif 'sorry' in k_lower or 'sad' in k_lower:
                            snapshot.reaction_sorry = _to_int(v)
                        elif 'anger' in k_lower or 'angry' in k_lower:
                            snapshot.reaction_anger = _to_int(v)
                        elif 'care' in k_lower:
                            snapshot.reaction_care = _to_int(v)
                elif metric == 'post_clicks':
                    snapshot.clicks = _to_int(val)
                elif metric == 'post_engaged_users':
                    snapshot.engaged_users = _to_int(val)
                elif metric == 'post_impressions':
                    snapshot.impressions = _to_int(val)
                elif metric == 'post_impressions_unique':
                    snapshot.reach = _to_int(val)
                elif metric == 'post_video_views':
                    snapshot.video_views = _to_int(val)
                elif metric == 'post_video_views_organic':
                    snapshot.video_views_organic = _to_int(val)
                elif metric == 'post_video_avg_time_watched':
                    snapshot.video_watch_time = _to_int(val)
                elif metric == 'post_video_view_time':
                    snapshot.video_view_time = _to_int(val)
                elif metric == 'post_video_complete_views_organic':
                    snapshot.video_complete_views = _to_int(val)
                elif metric == 'post_video_length':
                    snapshot.video_length = _to_int(val)
            insights_captured = any(not key.startswith('_') for key in insights)
            unavailable = insights.get('_unavailable_metrics', '')
            if unavailable:
                snapshot.unavailable_metrics = unavailable
                reasons = insights.get('_unavailable_reasons', {}) or {}
                detalle = ', '.join(f"{name}:{why}" for name, why in reasons.items())
                snapshot.error = f"Insights no disponibles: {detalle or unavailable}"
        
        # 4. Instagram Media Insights (posts/reels de Instagram)
        elif snapshot.platform.lower() == 'instagram' and ig_id:
            # Conteos públicos de IG vienen como like_count/comments_count.
            media = api_get(page_token, post_id, {'fields': 'like_count,comments_count,media_type'})
            if isinstance(media, dict) and 'error' not in media:
                snapshot.reactions = _to_int(media.get('like_count', 0))
                snapshot.comments = _to_int(media.get('comments_count', 0))

            ig_insights = capture_instagram_insights(page_token, post_id)
            if ig_insights and '_permission_error' not in ig_insights:
                insights_captured = any(not key.startswith('_') for key in ig_insights)
                snapshot.reach = _to_int(ig_insights.get('reach', snapshot.reach))
                snapshot.views = _to_int(ig_insights.get('views', snapshot.views))
                snapshot.saved = _to_int(ig_insights.get('saved', snapshot.saved))
                snapshot.total_interactions = _to_int(
                    ig_insights.get('total_interactions', snapshot.total_interactions)
                )
                if 'likes' in ig_insights:
                    snapshot.reactions = _to_int(ig_insights['likes'])
                if 'comments' in ig_insights:
                    snapshot.comments = _to_int(ig_insights['comments'])
                if 'shares' in ig_insights:
                    snapshot.shares = _to_int(ig_insights['shares'])
                if '_unavailable_metrics' in ig_insights:
                    snapshot.unavailable_metrics = ig_insights['_unavailable_metrics']
                    snapshot.error = f"Insights no disponibles: {snapshot.unavailable_metrics}"
            elif ig_insights.get('_permission_error'):
                snapshot.error = ig_insights['_permission_error']
                snapshot.unavailable_metrics = 'reach,views,total_interactions,saved'
        
        # 5. Instagram Account Insights (opcional, nivel cuenta)
        if ig_id and snapshot.window == 'E0':
            # Only capture account-level once per publication cycle
            try:
                acc_insights = capture_instagram_account_insights(page_token, ig_id)
                # Could store in separate fields or log
            except:
                pass
        
        snapshot.status = SnapshotStatus.CAPTURED.value
        snapshot.insights_available = insights_captured
        if not insights_captured:
            snapshot.status = SnapshotStatus.NO_DATA.value
            if not snapshot.error:
                snapshot.error = "Sin insights de Meta; solo conteos públicos"
        
    except Exception as e:
        snapshot.status = SnapshotStatus.FAILED.value
        snapshot.error = str(e)
    
    return snapshot


def run_capture_cycle(tenant_id: str) -> Dict[str, int]:
    env = load_tenant_env(tenant_id)
    user_token = env.get('META_ACCESS_TOKEN') or env.get('META_PAGE_ACCESS_TOKEN')
    page_id = env.get('FB_PAGE_ID') or env.get('META_PAGE_ID')
    
    if not user_token or not page_id:
        return {'error': 'Missing credentials', 'captured': 0, 'failed': 0}

    scheduled = ensure_snapshots_for_publications(tenant_id)
    
    page_token = get_page_token(user_token, page_id)
    if not page_token:
        return {'error': 'Could not get page token', 'captured': 0, 'failed': 0}
    
    ig_id = get_ig_id(user_token, page_id) or ""
    
    pending = get_pending_snapshots(tenant_id)
    
    results = {'scheduled': len(scheduled), 'captured': 0, 'failed': 0, 'skipped': 0, 'no_data': 0, 'observations': 0}
    rows_by_id = {
        (row.get('publication_id') or '').strip(): row
        for row in load_publication_log(tenant_id)
    }

    for snap in pending:
        updated = capture_snapshot(tenant_id, snap, page_token, ig_id)
        upsert_snapshot(tenant_id, updated)
        
        if updated.status == SnapshotStatus.CAPTURED.value:
            results['captured'] += 1
        elif updated.status == SnapshotStatus.FAILED.value:
            results['failed'] += 1
        elif updated.status == SnapshotStatus.NO_DATA.value:
            results['no_data'] += 1
        else:
            results['skipped'] += 1

        if updated.status in (SnapshotStatus.CAPTURED.value, SnapshotStatus.NO_DATA.value):
            row = rows_by_id.get(updated.publication_id, {})
            try:
                from modules.intelligence.experiment_log import sync_observation

                sync_observation(
                    tenant_id,
                    meta_id=updated.publication_id,
                    plataforma=(row.get('platform') or updated.platform),
                    contenido_referencia=(
                        row.get('piece') or row.get('asset_filename') or ''
                    ),
                    fecha=(row.get('date') or ''),
                    slot=(row.get('time') or ''),
                    hypothesis_id=(row.get('hypothesis_id') or '').strip(),
                    experiment_id=(row.get('experiment_id') or '').strip(),
                    window=updated.window,
                    interacciones=max(
                        updated.total_interactions,
                        updated.reactions + updated.comments + updated.shares,
                    ),
                )
                results['observations'] += 1
            except Exception as exc:  # noqa: BLE001 - no romper la captura
                results['observations_error'] = str(exc)
        
        time.sleep(1)

    # Las métricas de página son diarias: basta refrescarlas cada 3 horas
    # aunque el ciclo de publicaciones corra cada 15 minutos.
    last_capture = max(
        (row.get("captured_at_utc") or "" for row in load_page_metrics(tenant_id)),
        default="",
    )
    refresh_page = True
    if last_capture:
        try:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(last_capture)
            refresh_page = age >= timedelta(hours=3)
        except ValueError:
            pass
    if refresh_page:
        try:
            today = datetime.now(timezone.utc).date()
            page_rows = capture_page_insights_daily(
                page_token, page_id, today - timedelta(days=3), today
            )
            if page_rows:
                save_page_metrics(tenant_id, page_rows)
                results["page_days"] = len(page_rows)
        except Exception as exc:  # noqa: BLE001
            results["page_metrics_error"] = str(exc)

    return results


def _read_env_value(path: Path, key: str) -> str:
    if not path.is_file():
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        if name.replace("export ", "").strip() == key:
            return value.strip().strip("'\"")
    return ""


def _tenant_page_id(tenant_dir: Path) -> str:
    try:
        config = json.loads(resolve_config_path(tenant_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str((config.get("meta") or {}).get("page_id") or "")


def connected_tenants(base_path: Optional[Path] = None) -> List[str]:
    """Tenants con log de publicaciones y credenciales resolubles.

    Un tenant con ``.env`` propio siempre califica. Si no lo tiene, solo
    califica cuando su ``meta.page_id`` coincide con el ``FB_PAGE_ID`` del
    ``.env`` raíz: así el fallback global no captura métricas de otra página
    dentro del tenant equivocado.
    """
    root = Path(base_path) if base_path else Path(".")
    tenants_dir = root / "tenants"
    if not tenants_dir.is_dir():
        return []
    root_page_id = _read_env_value(root / ".env", "FB_PAGE_ID")
    tenants = []
    for tenant_dir in sorted(tenants_dir.iterdir()):
        if not tenant_dir.is_dir():
            continue
        if not (tenant_dir / "publication_log_week2.csv").exists():
            continue
        if (tenant_dir / ".env").exists():
            tenants.append(tenant_dir.name)
            continue
        if root_page_id and _tenant_page_id(tenant_dir) == root_page_id:
            tenants.append(tenant_dir.name)
    return tenants


def run_all_tenants_cycle(base_path: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """Ciclo completo de intelligence con latido para el watchdog.

    Debe ejecutarse con el directorio de trabajo en la raíz del repo: las rutas
    del ledger son relativas a ``tenants/<id>/``.
    """
    root = Path(base_path) if base_path else Path(".")
    results: Dict[str, Dict[str, Any]] = {}
    for tenant_id in connected_tenants(root):
        try:
            results[tenant_id] = run_capture_cycle(tenant_id)
        except Exception as exc:  # noqa: BLE001
            results[tenant_id] = {"error": f"{type(exc).__name__}: {exc}"}
    heartbeat = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tenants": results,
        "failed": [tenant for tenant, result in results.items() if result.get("error")],
    }
    path = root / "logs" / "intelligence" / "last.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(heartbeat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return results


# ==============================================================================
# VALIDATOR
# ==============================================================================

def validate_snapshot_ledger(tenant_id: str) -> Dict[str, Any]:
    snapshots = load_snapshot_log(tenant_id)
    
    total = len(snapshots)
    by_status = {}
    by_window = {}
    by_platform = {}
    errors = []
    incomplete = []
    
    for snap in snapshots:
        by_status[snap.status] = by_status.get(snap.status, 0) + 1
        by_window[snap.window] = by_window.get(snap.window, 0) + 1
        by_platform[snap.platform] = by_platform.get(snap.platform, 0) + 1
        
        if snap.status == SnapshotStatus.FAILED.value:
            errors.append(f"{snap.snapshot_id}: {snap.error}")
    
    # Check for missing windows per publication
    pub_windows = {}
    for snap in snapshots:
        if snap.publication_id not in pub_windows:
            pub_windows[snap.publication_id] = set()
        pub_windows[snap.publication_id].add(snap.window)
    
    for pub_id, windows in pub_windows.items():
        if len(windows) < 3:
            missing = set(['E0', 'E24', 'E72']) - windows
            incomplete.append(f"{pub_id}: missing {missing}")
    
    return {
        'tenant_id': tenant_id,
        'total_snapshots': total,
        'by_status': by_status,
        'by_window': by_window,
        'by_platform': by_platform,
        'incomplete_publications': incomplete,
        'errors': errors,
        'valid': len(errors) == 0 and len(incomplete) == 0
    }


# ==============================================================================
# CLI
# ==============================================================================

def discover_tenants() -> List[str]:
    tenants = []
    tenants_dir = Path('tenants')
    if not tenants_dir.exists():
        return []
    for tenant_dir in tenants_dir.iterdir():
        if not tenant_dir.is_dir():
            continue
        env_path = tenant_dir / '.env'
        if env_path.exists():
            with open(env_path) as f:
                content = f.read()
                if 'META_ACCESS_TOKEN' in content and 'FB_PAGE_ID' in content:
                    tenants.append(tenant_dir.name)
    return tenants


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) < 2:
        print("Uso: python3 -m modules.intelligence.metrics_snapshot <tenant_id|--all-tenants> <comando>")
        print("Comandos: schedule, capture, validate, list, normalize, dedupe, backfill-interactions")
        sys.exit(1)
    
    if sys.argv[1] == '--all-tenants':
        tenant_ids = discover_tenants()
        if not tenant_ids:
            print("No tenants found")
            sys.exit(1)
    else:
        tenant_ids = [sys.argv[1]]
    
    if len(sys.argv) < 3:
        print("Comando requerido: schedule, capture, validate, list, normalize, dedupe, backfill-interactions")
        sys.exit(1)
    
    cmd = sys.argv[2]
    
    for tenant in tenant_ids:
    
        if cmd == 'list':
            snaps = load_snapshot_log(tenant)
            print(f"Snapshots ({tenant}): {len(snaps)}")
            for s in snaps[-10:]:
                print(f"  {s.snapshot_id} | {s.window} | {s.status} | {s.publication_id[:20]}... | insights={s.insights_available}")

        elif cmd == 'normalize':
            result = normalize_snapshot_log(tenant)
            print(f"Normalización ({tenant}): {result}")

        elif cmd == 'backfill-interactions':
            result = backfill_total_interactions(
                tenant, dry_run='--dry-run' in sys.argv[3:]
            )
            print(f"Backfill total_interactions ({tenant}): {result}")

        elif cmd == 'dedupe':
            result = dedupe_snapshot_log(tenant, dry_run='--dry-run' in sys.argv[3:])
            print(f"Deduplicación ({tenant}): {result}")
        
        elif cmd == 'validate':
            result = validate_snapshot_ledger(tenant)
            print(f"Validación ({tenant}): {'PASS' if result['valid'] else 'FAIL'}")
            print(f"  Total: {result['total_snapshots']}")
            print(f"  By status: {result['by_status']}")
            print(f"  By window: {result['by_window']}")
            print(f"  Incomplete: {result['incomplete_publications']}")
            if result['errors']:
                print(f"  Errors: {result['errors']}")
        
        elif cmd == 'capture':
            result = run_capture_cycle(tenant)
            print(f"Captura ({tenant}): {result}")
        
        elif cmd == 'schedule':
            created = ensure_snapshots_for_publications(tenant)
            print(f"Snapshots programados ({tenant}): {len(created)}")
            for snap in created:
                print(f"  {snap.snapshot_id} | {snap.window} | {snap.target_at_utc} | {snap.publication_id}")
