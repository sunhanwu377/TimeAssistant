from pathlib import Path


def test_serves_built_assets_from_frontend_dist_assets_dir(client):
    static_dir = Path(client.application.static_folder)
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    asset_file = assets_dir / "test-asset.js"
    asset_file.write_text("console.log('ok');", encoding="utf-8")

    try:
        response = client.get("/assets/test-asset.js")
        assert response.status_code == 200
        assert b"console.log('ok');" in response.data
    finally:
        if asset_file.exists():
            asset_file.unlink()
