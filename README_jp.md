# local-workflow-core（日本語版）

`local-workflow-core` は、業務オーケストレーション・データ変換・監査証跡をローカルで実行するためのローカルファースト実行レイヤです。  
ERP / SaaS / Excel への直接依存を、業務を止めずに段階的に弱めることを目的としています。

## 10秒ピッチ
ワークフローをローカル実行し、入力データを標準スキーマへ正規化し、改ざん検知可能な監査証跡を標準で出力します。

## このOSSの目的
多くのチームはベンダー固有APIやExcel中心の運用にロックインされています。  
本プロジェクトは以下を提供します。
- ローカルでのワークフロー実行
- 異種データの標準スキーマ変換
- 改ざん検知可能な監査イベント記録
- 段階移行（`shadow -> canary -> full`）とロールバック

## スコープ
対象:
- ローカルファーストなワークフロー実行コア
- 標準データ変換レイヤ
- 追記専用の監査レジャー
- 外部連携のための adapter / port 抽象

対象外（v0.x）:
- ERPの全面置き換え
- ベンダー別エンタープライズ拡張パック
- 完全クラウドレス運用の保証

## プロジェクト構成
```text
src/local_workflow_core/
  api/             # FastAPI surface
  domain/          # Core domain models
  ports/           # Interface contracts
  adapters/        # Vendor/system adapters
  orchestration/   # Workflow engine
  transform/       # Canonical transformation
  audit/           # Audit ledger
  policy/          # Runtime and release policy checks
```

## クイックスタート
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
pytest
uvicorn local_workflow_core.api.app:app --reload
```

## ワークフローテンプレート（初期5ワークフローテンプレート）
- `configs/workflows/order_intake_workflow.json`
- `configs/workflows/invoice_reconciliation_workflow.json`
- `configs/workflows/journal_audit_workflow.json`
- `configs/workflows/erp_order_snapshot_workflow.json`
- `configs/workflows/saas_auth_smoke_workflow.json`（ソケットバインド不要のオフラインモック対応）

テンプレートをまとめてオフライン実行:
```bash
make run-workflows
make sli-offline
make sli-gate-offline
```

標準オフライン検証を順序固定で実行:
```bash
make verify-offline
```

拡張ガバナンス/ロールアウト検証を実行:
```bash
make sbom-offline
make sbom-gate-offline
make rollout-guard-offline
make sli-history-offline
make audit-integrity-gate-offline
make checksum-gate-offline
```

ガバナンス検証を一括実行:
```bash
make verify-governance-offline
```

サンプルERP DBを明示的に作成:
```bash
make init-sample-erp
```

ワークフロー単体実行:
```bash
PYTHONPATH=src python scripts/run_workflow.py \
  --workflow configs/workflows/order_intake_workflow.json \
  --rollout-mode full \
  --pretty
```

SaaS認証スモークフローをオフライン実行（ソケットバインドなし）:
```bash
make run-saas-auth-smoke-offline
```
`configs/workflows/saas_auth_smoke_workflow.json` を使い、in-process モック転送で以下を検証します。
- `api_key`
- `bearer (env)`
- `oauth_client_credentials`

任意の環境変数オーバーライド:
- `LWC_SAAS_API_KEY`
- `LWC_SAAS_BEARER_TOKEN`
- `LWC_SAAS_OAUTH_CLIENT_ID`
- `LWC_SAAS_OAUTH_CLIENT_SECRET`
- `LWC_SAAS_OAUTH_ACCESS_TOKEN`

## オフライン検証（外部パッケージインストール不可環境向け）
インターネット経由でパッケージを導入できない環境では、以下を実行してください。
```bash
make test-offline
```
`PYTHONPATH=src` で標準ライブラリの `unittest` を実行します。

## API（初期）
- `GET /health`
- `GET /config`
- `POST /workflow-runs`

## ガバナンスとセキュリティ
- ライセンス: Apache-2.0
- 脆弱性報告: `SECURITY.md`
- コントリビューション手順: `CONTRIBUTING.md`
- プロジェクト統治: `GOVERNANCE.md`
- リリース手順: `RELEASING.md`

## ロードマップ（短期）
1. adapter 契約テストの強化
2. 署名付きリリース成果物 + SBOM CIゲート
3. canary / rollback ポリシーの自動化

## オフラインリリースゲート
```bash
make gate-offline
```
必須OSSガバナンスファイルを検査し、`critical=0` と `high=0` を強制します。

## オフライン運用プレイブック（SBOM / Rollout / SLI履歴 / Integrity）
標準のオフラインガバナンスフローは以下です。
```bash
make verify-governance-offline
```

明示シーケンス:
```bash
make run-workflows
make sbom-offline
make sbom-gate-offline
make rollout-guard-offline
make sli-history-offline
make sli-gate-offline
make audit-integrity-gate-offline
make gate-offline
make checksum-gate-offline
```

新規ターゲットのクイック実行:
```bash
make audit-integrity-gate-offline
make checksum-manifest-offline
make checksum-gate-offline
make verify-governance-offline
```

ターゲット概要:
- `make sbom-offline`: `scripts/generate_sbom_offline.py` を実行して `sbom.json` を生成
- `make sbom-gate-offline`: SBOMポリシー制約を検証
- `make rollout-guard-offline`: `data/sli-latest.json` を作成し、JSONモードで rollout guard を実行
- `make sli-history-offline`: SLI履歴を生成し、傾向/劣化を確認
- `scripts/audit_integrity_gate_offline.py`: 監査レジャー連鎖と最小イベント数を検証
- `scripts/checksum_gate_offline.py`: SHA-256 を計算し、manifest 生成または照合ゲートを実行
- `make audit-integrity-gate-offline`: 既定値で `audit_integrity_gate_offline.py` を実行
- `make checksum-manifest-offline`: ガバナンス対象ファイルのチェックサムスナップショットを生成
- `make checksum-gate-offline`: `examples/checksum_manifest.json` と照合して整合性を検証

## Rollout制御
- `LWC_ROLLOUT_MODE=full|shadow|canary`
- `LWC_CANARY_PERCENT=0..100`
- `LWC_AUDIT_PATH=<path>`

## オペレータ向けWebコンソール（非エンジニア経路）
- ブラウザUIで `run_workflow`、`rollout_guard_offline`、`sli_gate_offline`、`audit_integrity_gate_offline`、`checksum_gate_offline` を順番に実行するステップを提示します。
- オペレータは `shadow -> canary -> full` といった段階移行をクリック操作で進められ、`CANARY_HOLD`/`ROLLBACK` 判定が出ると通知を受け取り次のアクション候補が表示されます。
- CLIは引き続き利用可能ですが、UIは同じコマンドを説明付きで可視化し、非エンジニアでも安全に操作できるようガイドします。

### オペレータステージマイグレーションの実装
- `scripts/operator_stage_migration.py` は CLI シーケンスを順次実行してステップごとの JSON 要約を出力します（UI/自動化との連携用）。  
- `scripts/operator_stage_api.py` は HTTP エンドポイント（`POST /run-stage`, `POST /run-rollback`）を公開し、非エンジニア UI が同じ JSON を取得できるようにします。レスポンスには `session_id`/`operator_id`/`stage`/`workflow`/`success`/`summary` を含む `session` ブロックが含まれ、UI と監査が同じテレメトリを参照できます。  
- `scripts/operator_stage_ci.py` は CI 用ラッパーで、指定ワークフローを実行して `artifacts/operator_stage_summary.json` に結果を記録し、ゲート失敗で非ゼロ終了コードを返します。  
- 操作結果は `data/operator_stage_sessions.jsonl` に追記され、`session_id`/`operator_id`/`stage`/`workflow`/`steps`/`success` を含む JSON が UI と監査担当者に提供されます。  
- `scripts/operator_stage_rollback.py` は rollback 判断専用の gate シーケンスで、rollout guard・SLI gate・audit integrity gate・checksum gate を順次実行し、その JSON 要約を UI に返します。

## Adapters
- `in_memory`: ローカル補助アクション（`echo`, `summarize_amounts`, 照合チェック）
- `csv`: ローカルCSV取り込み（`load_csv`, `lookup_csv`）
- `canonical`: 標準スキーマ正規化（`to_canonical`, `canonical_from_rows`, `validate_required_fields`）
- `erp_sqlite`: SQLiteを用いたERP風 query/execute（`query`, `execute`）
- `saas_http`: SaaS向けHTTPリクエスト（`request`）
  - 認証モード:
    - `api_key`: `{ "type": "api_key", "header": "X-API-Key", "value|value_env": ... }`
    - `bearer`: `{ "type": "bearer", "token|token_env": ... }`
    - `oauth_client_credentials`: token endpoint + client credentials flow

## SLIメトリクス
`scripts/sli_report.py` は監査レジャーから以下を算出します。
- `workflow_success_rate`
- `workflow_completion_rate`
- `shadow_mismatch_rate`
- `dependency_call_ratio`
- `chain_breaks`
- `audit_event_count`

`scripts/sli_gate_offline.py` はオフラインゲートの閾値判定を実行します。
