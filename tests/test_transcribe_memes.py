from pathlib import Path

from scripts.transcribe_memes import load_index, meme_text_index_path, save_index


def test_uses_existing_canonical_data_index(tmp_path):
    tenant = tmp_path / "tenants" / "universe"
    data_index = tenant / "data" / "assets_meme_text.csv"
    data_index.parent.mkdir(parents=True)
    data_index.write_text(
        "asset_ref,filename,folder,meme_text,status,model,source\n"
        "260740,260740 - Wilfred.png,Junio,texto existente,transcrito,vision,vision\n",
        encoding="utf-8",
    )

    assert meme_text_index_path("universe", tmp_path) == data_index
    index = load_index(data_index)
    index["260741 - Elara.png"] = {"asset_ref": "260741", "filename": "260741 - Elara.png", "folder": "Junio", "meme_text": "nuevo texto", "status": "transcrito", "model": "vision", "source": "vision"}
    save_index(data_index, index)

    reloaded = load_index(data_index)
    assert reloaded["260740 - Wilfred.png"]["meme_text"] == "texto existente"
    assert reloaded["260741 - Elara.png"]["meme_text"] == "nuevo texto"
    assert not (tenant / "assets_meme_text.csv").exists()


def test_preserves_legacy_index_when_it_is_the_only_existing_index(tmp_path):
    legacy_index = tmp_path / "tenants" / "universe" / "assets_meme_text.csv"
    legacy_index.parent.mkdir(parents=True)
    legacy_index.write_text("filename,meme_text\na.png,texto\n", encoding="utf-8")

    assert meme_text_index_path("universe", tmp_path) == legacy_index


def test_new_tenant_defaults_to_data_index(tmp_path):
    expected = tmp_path / "tenants" / "new-tenant" / "data" / "assets_meme_text.csv"
    assert meme_text_index_path("new-tenant", tmp_path) == expected
