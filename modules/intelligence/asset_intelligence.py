"""
Asset Intelligence Bridge
=========================
Provides programmatic access to the Asset Performance Ledger for the
calendar-planner and other agents. Enables intelligent reuse decisions.
"""

import csv
import os
import re
from datetime import date, datetime
from typing import List, Dict, Optional, Literal
from pathlib import Path

Tier = Literal["TOP", "MID", "LOW"]

class AssetIntelligence:
    def __init__(self, tenant: str = "universe", base_path: Optional[Path] = None):
        self.tenant = tenant
        self.base_dir = Path(base_path) if base_path is not None else Path(__file__).resolve().parents[2]
        self.ledger_path = self.base_dir / "tenants" / tenant / "data" / "meta_exports" / "asset_performance_ledger.csv"
        self._cache = None
        self._cache_mtime = 0

    def _load_ledger(self) -> List[Dict]:
        """Load and cache the ledger"""
        if not self.ledger_path.exists():
            return []

        mtime = self.ledger_path.stat().st_mtime
        if self._cache is not None and mtime == self._cache_mtime:
            return self._cache

        assets = []
        with open(self.ledger_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Convert numeric fields
                for field in ['pub_count', 'avg_impressions', 'avg_interactions',
                             'engagement_rate', 'total_views', 'total_shares',
                             'total_saves', 'total_reactions']:
                    if row.get(field):
                        try:
                            row[field] = float(row[field])
                        except ValueError:
                            row[field] = 0.0
                assets.append(row)

        self._cache = assets
        self._cache_mtime = mtime
        return assets

    def get_top_assets(self,
                       character: Optional[str] = None,
                       min_tier: Tier = "TOP",
                       limit: int = 20) -> List[Dict]:
        """
        Get highest performing assets, optionally filtered by character.

        Args:
            character: Filter by character name (Evan, Maeve, Kael, etc.)
            min_tier: Minimum tier ("TOP", "MID", "LOW")
            limit: Maximum results

        Returns:
            List of asset dicts sorted by avg_impressions desc
        """
        assets = self._load_ledger()

        # Tier filter
        tier_order = {"TOP": 3, "MID": 2, "LOW": 1}
        min_level = tier_order.get(min_tier, 3)
        assets = [a for a in assets if tier_order.get(a.get('tier', ''), 0) >= min_level]

        # Character filter
        if character:
            assets = [a for a in assets if character.lower() in a.get('character', '').lower()]

        # Sort by avg_impressions descending
        assets.sort(key=lambda x: x.get('avg_impressions', 0), reverse=True)

        return assets[:limit]

    def get_asset_by_filename(self, filename: str) -> Optional[Dict]:
        """Get full asset record by exact filename"""
        assets = self._load_ledger()
        for a in assets:
            if a.get('asset_filename') == filename:
                return a
        return None

    @staticmethod
    def _parse_publication_date(value: str) -> Optional[date]:
        """Parse only explicit publication dates; never infer from filenames."""
        value = (value or "").strip()
        if not value or value.lower() in {"total", "--", "n/a", "none"}:
            return None
        for fmt in ("%Y-%m-%d", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None

    def _load_last_used_dates(self) -> Dict[str, date]:
        """Build filename -> latest proven publication date from tenant-local sources."""
        latest: Dict[str, date] = {}

        def add(filename: str, raw_date: str) -> None:
            filename = (filename or "").strip()
            published = self._parse_publication_date(raw_date)
            if not filename or filename == "-" or published is None:
                return
            if filename not in latest or published > latest[filename]:
                latest[filename] = published

        tenant_dir = self.base_dir / "tenants" / self.tenant
        validated = (
            tenant_dir / "reports" / "historical_intelligence_2026"
            / "validated_2026-12-16" / "asset_publication_metrics_validated_2026.csv"
        )
        if validated.is_file():
            try:
                with validated.open("r", encoding="utf-8-sig", newline="") as handle:
                    for row in csv.DictReader(handle):
                        if not str(row.get("asset_status") or "").startswith("confirmed_"):
                            continue
                        add(row.get("asset_filename", ""), row.get("published_at", "") or row.get("metric_published_at_local", ""))
            except (OSError, csv.Error):
                pass

        data_dir = tenant_dir / "data"
        export_dir = data_dir / "meta_exports"
        for path in sorted(export_dir.glob("*Contenido_Fecha de publicación_Resumen_*.csv")):
            try:
                with path.open("r", encoding="utf-8-sig", newline="") as handle:
                    reader = csv.DictReader(handle)
                    fields = reader.fieldnames or []
                    asset_col = next((h for h in fields if h.strip().upper() in {"ASSET", "ASSET NAME"}), None)
                    date_col = next((h for h in fields if "HORA DE PUBLICACIÓN" in h.strip().upper()), None)
                    if asset_col and date_col:
                        for row in reader:
                            add(row.get(asset_col, ""), row.get(date_col, ""))
            except (OSError, csv.Error):
                continue

        candidates = list(export_dir.glob("*_manual_asset_log.csv")) + [
            self.base_dir / "tenants" / self.tenant / "publication_log_week2.csv",
            data_dir / "publication_log_week2.csv",
        ]
        for path in candidates:
            if not path.is_file():
                continue
            try:
                with path.open("r", encoding="utf-8-sig", newline="") as handle:
                    reader = csv.DictReader(line for line in handle if not line.lstrip().startswith("#"))
                    fields = reader.fieldnames or []
                    asset_col = next((h for h in fields if h and h.strip().lower() == "asset_filename"), None)
                    date_col = next((h for h in fields if h and h.strip().lower() in {"date", "published_at"}), None)
                    if asset_col and date_col:
                        for row in reader:
                            add(row.get(asset_col, ""), row.get(date_col, ""))
            except (OSError, csv.Error):
                continue
        return latest

    def get_assets_for_reuse(
        self,
        character: Optional[str] = None,
        exclude_recent_days: int = 30,
        as_of: Optional[date] = None,
    ) -> List[Dict]:
        """Return reuse candidates, excluding recent assets; unknown dates fail closed."""
        if exclude_recent_days < 0:
            raise ValueError("exclude_recent_days must be >= 0")
        assets = self.get_top_assets(character=character, min_tier="MID", limit=50)
        candidates = [
            a for a in assets
            if a.get("engagement_rate", 0) > 0.5 and a.get("avg_interactions", 0) > 10
        ]
        if exclude_recent_days == 0:
            return candidates

        today = as_of or date.today()
        cutoff = today.fromordinal(today.toordinal() - exclude_recent_days)
        last_used = self._load_last_used_dates()
        eligible = []
        for asset in candidates:
            filename = str(asset.get("asset_filename", "")).strip()
            last_used_date = last_used.get(filename)
            if last_used_date is not None and last_used_date < cutoff:
                eligible.append(asset)
        return eligible

    def get_character_performance(self) -> Dict[str, Dict]:
        """Get aggregated stats per character"""
        assets = self._load_ledger()
        chars = {}

        for a in assets:
            char = a.get('character', 'Unknown')
            if not char:
                char = 'Unknown'

            if char not in chars:
                chars[char] = {
                    'count': 0,
                    'total_impressions': 0,
                    'total_interactions': 0,
                    'top_count': 0,
                    'avg_engagement': 0
                }

            c = chars[char]
            c['count'] += 1
            c['total_impressions'] += a.get('avg_impressions', 0)
            c['total_interactions'] += a.get('avg_interactions', 0)
            if a.get('tier') == 'TOP':
                c['top_count'] += 1

        # Calculate averages
        for char, stats in chars.items():
            if stats['count'] > 0:
                stats['avg_impressions'] = round(stats['total_impressions'] / stats['count'], 2)
                stats['avg_interactions'] = round(stats['total_interactions'] / stats['count'], 2)
                stats['avg_engagement'] = round(
                    (stats['total_interactions'] / stats['total_impressions'] * 100)
                    if stats['total_impressions'] > 0 else 0, 2
                )

        return chars

    def get_format_performance(self) -> Dict[str, Dict]:
        """Analyze performance by format/type (Existencial, humor, etc.)"""
        assets = self._load_ledger()
        formats = {}

        for a in assets:
            fname = a.get('asset_filename', '')
            # Detect format from filename
            fmt = "Unknown"
            if "Existencial" in fname:
                fmt = "Existencial"
            elif "humor" in fname.lower():
                fmt = "Humor"
            elif any(c in fname for c in ["Evan", "Maeve", "Kael", "Wilfred", "Elara", "Kiri", "Fantasma", "Ganso"]):
                fmt = "Character"

            if fmt not in formats:
                formats[fmt] = {'count': 0, 'total_impressions': 0, 'top_count': 0}

            f = formats[fmt]
            f['count'] += 1
            f['total_impressions'] += a.get('avg_impressions', 0)
            if a.get('tier') == 'TOP':
                f['top_count'] += 1

        for fmt, stats in formats.items():
            if stats['count'] > 0:
                stats['avg_impressions'] = round(stats['total_impressions'] / stats['count'], 2)
                stats['top_rate'] = round(stats['top_count'] / stats['count'] * 100, 1)

        return formats


# Convenience function for planner integration
def get_reuse_recommendations(tenant: str = "universe",
                              character: Optional[str] = None,
                              count: int = 10,
                              base_path: Optional[Path] = None) -> List[Dict]:
    """Simple function for planner to call"""
    ai = AssetIntelligence(tenant, base_path=base_path)
    return ai.get_assets_for_reuse(character=character)[:count]


if __name__ == "__main__":
    # Demo
    ai = AssetIntelligence("universe")

    print("=== TOP Assets (General) ===")
    for a in ai.get_top_assets(min_tier="TOP", limit=5):
        print(f"  {a['asset_filename'][:50]:50s} | {a['character']:10s} | {a['avg_impressions']:>10.0f} imp | {a['engagement_rate']:.2f}%")

    print("\n=== TOP Assets (Evan) ===")
    for a in ai.get_top_assets(character="Evan", min_tier="TOP", limit=5):
        print(f"  {a['asset_filename'][:50]:50s} | {a['avg_impressions']:>10.0f} imp")

    print("\n=== Character Performance ===")
    for char, stats in sorted(ai.get_character_performance().items(), key=lambda x: x[1]['avg_impressions'], reverse=True):
        if stats['count'] > 1:
            print(f"  {char:12s} | {stats['count']:3d} posts | {stats['avg_impressions']:>10.0f} avg imp | {stats['top_count']:2d} TOP | {stats['avg_engagement']:.2f}% eng")

    print("\n=== Format Performance ===")
    for fmt, stats in sorted(ai.get_format_performance().items(), key=lambda x: x[1]['avg_impressions'], reverse=True):
        print(f"  {fmt:15s} | {stats['count']:3d} posts | {stats['avg_impressions']:>10.0f} avg imp | {stats['top_rate']:.1f}% TOP")
