# sync_a_to_b.py
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import yaml

# 開発: https://cloud.dify.ai/app/491afed7-16b2-4a5a-b334-60b1ea0d5edc/workflow
APP_A_ID = "491afed7-16b2-4a5a-b334-60b1ea0d5edc"
# プレビュー: https://cloud.dify.ai/app/2fe20ed5-ce61-4af2-8a11-0ac9e8621a88/workflow
APP_B_ID = "2fe20ed5-ce61-4af2-8a11-0ac9e8621a88"


def find_difyctl() -> str:
    base_dir = Path(__file__).resolve().parent
    local_appdata = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    for candidate in [base_dir / "difyctl.exe", base_dir / "difyctl"]:
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("difyctl")
    if found:
        return found
    for candidate in [
        Path.home() / ".local" / "bin" / "difyctl",
        local_appdata / "difyctl" / "bin" / "difyctl.exe",
    ]:
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError("difyctl が見つかりません。手順1のインストールを実行してください。")


DIFYCTL = find_difyctl()


def run_difyctl(args: list[str]) -> dict:
    res = subprocess.run(
        [DIFYCTL, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"difyctl失敗 ({' '.join(args)}):\n{res.stderr.strip()}")
    return json.loads(res.stdout) if res.stdout.strip() else {}


def main() -> None:
    # 1. プレビュー側の現在の環境変数（Secret含む）・アプリ名・draft_hashを退避
    print("[1/4] プレビューの現在の環境変数とdraft_hashを退避中...")
    export_b = run_difyctl([
        "export", "console_app", "dsl",
        "--app-id", APP_B_ID,
        "--include-secret",
    ])
    draft_hash_b = export_b["draft_hash"]
    dsl_b = yaml.safe_load(export_b["data"])
    app_name_b = dsl_b.get("app", {}).get("name")

    envs_b = dsl_b.get("workflow", {}).get("environment_variables") or []
    b_val_map = {
        item["name"]: "" if item.get("value") is None else str(item["value"])
        for item in envs_b
        if "name" in item
    }

    # 2. 開発側の最新DSLを取得
    print("[2/4] 開発の最新DSLを取得中...")
    yaml_a = run_difyctl(["export", "console_app", "dsl", "--app-id", APP_A_ID])["data"]

    # 3. プレビューの下書きへ上書きインポート（アプリ名「プレビュー」を維持）
    print("[3/4] プレビューの下書きへDSLを上書き中...")
    import_args = [
        "import", "console_app", "dsl",
        "--mode", "yaml-content",
        "--yaml-content", yaml_a,
        "--app-id", APP_B_ID,
        "--draft-hash", draft_hash_b,
    ]
    if app_name_b:
        import_args.extend(["--name", app_name_b])

    imp_res = run_difyctl(import_args)
    if str(imp_res.get("status", "")).startswith("pending"):
        run_difyctl(["confirm", "console_app", "dsl_import", "--import-id", imp_res["id"]])

    # 4. 退避していたプレビュー側の環境変数を変数名一致で自動復元
    print("[4/4] プレビューの環境変数を復元中...")
    new_envs_b = run_difyctl(["get", "console_app", "env", "--app-id", APP_B_ID]).get("data", [])
    updated, skipped = [], []
    for item in new_envs_b:
        name, env_id, vtype = item["name"], item["id"], item["value_type"]
        if name not in b_val_map or (vtype == "secret" and b_val_map[name] == ""):
            skipped.append(name)
            continue
        run_difyctl([
            "set", "console_app", "env",
            "--app-id", APP_B_ID,
            "--env-id", env_id,
            "--name", name,
            "--value", b_val_map[name],
            "--value-type", vtype,
        ])
        updated.append(name)

    print(f"完了: {len(updated)}件の環境変数を復元しました -> {updated}")
    if skipped:
        print(f"要確認（プレビュー側に未設定の新規変数）: {skipped}", file=sys.stderr)


if __name__ == "__main__":
    main()