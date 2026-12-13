# make_preview_dsl.py
from pathlib import Path
import zipfile
import yaml

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "開発.ifpkg"   # 旧版Difyで .yml が出る場合は "開発.yml" に変更
OUTPUT_YML = BASE_DIR / "preview.yml"

PREVIEW_APP_NAME = "プレビュー"
PREVIEW_ENV = {
    "A": "プレビュー",
    "B": "プレビュー",
    "C": "プレビュー",
}


def load_dsl_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"{path.name} がスクリプトと同じフォルダにありません。")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            if "app.yaml" in names:
                target = "app.yaml"
            else:
                yaml_files = [
                    n for n in names
                    if n.endswith((".yaml", ".yml")) and Path(n).name != "manifest.yaml"
                ]
                if not yaml_files:
                    raise ValueError(f"{path.name} 内にDSL用のYAMLが見つかりません。")
                target = yaml_files[0]
            return zf.read(target).decode("utf-8")
    return path.read_text(encoding="utf-8")


def main() -> None:
    data = yaml.safe_load(load_dsl_text(INPUT_FILE))

    if isinstance(data.get("app"), dict):
        data["app"]["name"] = PREVIEW_APP_NAME

    replaced, untouched = [], []
    for item in data.get("workflow", {}).get("environment_variables") or []:
        name = item.get("name")
        if name in PREVIEW_ENV:
            val = PREVIEW_ENV[name]
            item["value"] = val if item.get("value_type") == "number" else str(val)
            replaced.append(name)
        else:
            untouched.append(name)

    OUTPUT_YML.write_text(
        yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=100000),
        encoding="utf-8",
    )
    print(f"完了: {OUTPUT_YML.name} を出力しました（差し替え変数: {replaced}）")
    if untouched:
        print(f"注意: PREVIEW_ENV 未定義のため開発値のままの変数: {untouched}")


if __name__ == "__main__":
    main()