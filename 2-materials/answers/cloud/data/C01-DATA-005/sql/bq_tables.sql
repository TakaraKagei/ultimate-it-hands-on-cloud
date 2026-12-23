-- 店長の対応表と、会員キーを作るための秘密の文字。どちらも元のデータセットに置き、店長や分析担当からは見えない
CREATE TABLE IF NOT EXISTS uitho_sakura.store_managers (
  principal STRING NOT NULL,   -- Google アカウントのメールアドレス
  store_id STRING NOT NULL
);
CREATE TABLE IF NOT EXISTS uitho_sakura.secrets (salt STRING NOT NULL);
INSERT INTO uitho_sakura.secrets (salt)
SELECT TO_HEX(SHA256(GENERATE_UUID())) FROM UNNEST([1])
WHERE NOT EXISTS (SELECT 1 FROM uitho_sakura.secrets);
