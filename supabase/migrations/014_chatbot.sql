-- 014_chatbot.sql — pivot AI: buang vektor, KB + rate limit untuk chatbot n8n
-- Rujukan: docs/rencana/RENCANA-CHATBOT-AI.md Fase 2 (Rev 2.1)
-- Forward-only. Password role n8n_chat di-set MANUAL (jangan di git):
--   ALTER ROLE n8n_chat LOGIN PASSWORD '<acak panjang>';

-- (a) Buang vektor (004_vector.sql). FastAPI sudah dihapus; tidak ada konsumen lain.
DROP FUNCTION IF EXISTS match_documents;
DROP TABLE IF EXISTS documents;
DROP EXTENSION IF EXISTS vector;

-- Konvensi Supabase: ekstensi di skema extensions
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions;

-- (b) Role n8n: least-privilege, akses lewat policy RLS eksplisit
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'n8n_chat') THEN
    CREATE ROLE n8n_chat NOLOGIN;
  END IF;
END $$;
GRANT USAGE ON SCHEMA public, extensions TO n8n_chat;
-- operator % dan similarity() pg_trgm ada di skema extensions
ALTER ROLE n8n_chat SET search_path = public, extensions;

-- (c) Knowledge base: satu baris per bagian per bahasa
CREATE TABLE IF NOT EXISTS kb_articles (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  type       text NOT NULL CHECK (type IN ('faq','policy','guide')),
  ref        text NOT NULL,
  locale     text NOT NULL CHECK (locale IN ('id','en')),
  title      text NOT NULL,
  body       text NOT NULL,
  tags       text[] NOT NULL DEFAULT '{}',
  tsv        tsvector GENERATED ALWAYS AS
             (to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(body,''))) STORED,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (ref, locale)
);
CREATE INDEX IF NOT EXISTS idx_kb_tsv        ON kb_articles USING gin (tsv);
CREATE INDEX IF NOT EXISTS idx_kb_title_trgm ON kb_articles USING gin (title extensions.gin_trgm_ops);

-- (d) Rate limit chatbot. bucket_key = 'user:<uuid>' | 'ip:<addr>'
CREATE TABLE IF NOT EXISTS chat_usage (
  bucket_key   text        NOT NULL,
  window_start timestamptz NOT NULL,
  count        integer     NOT NULL DEFAULT 0,
  PRIMARY KEY (bucket_key, window_start)
);

-- (e) Hak akses minimum + policy RLS
GRANT SELECT ON products, product_variants, assembly_guides, categories, kb_articles TO n8n_chat;
GRANT SELECT, INSERT, UPDATE, DELETE ON chat_usage TO n8n_chat;

ALTER TABLE kb_articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_usage  ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS n8n_read_products   ON products;
DROP POLICY IF EXISTS n8n_read_variants   ON product_variants;
DROP POLICY IF EXISTS n8n_read_guides     ON assembly_guides;
DROP POLICY IF EXISTS n8n_read_categories ON categories;
DROP POLICY IF EXISTS n8n_read_kb         ON kb_articles;
DROP POLICY IF EXISTS n8n_rw_usage        ON chat_usage;

CREATE POLICY n8n_read_products   ON products         FOR SELECT TO n8n_chat USING (status = 'published');
CREATE POLICY n8n_read_variants   ON product_variants FOR SELECT TO n8n_chat USING (is_active);
CREATE POLICY n8n_read_guides     ON assembly_guides  FOR SELECT TO n8n_chat USING (true);
CREATE POLICY n8n_read_categories ON categories       FOR SELECT TO n8n_chat USING (is_active);
CREATE POLICY n8n_read_kb         ON kb_articles      FOR SELECT TO n8n_chat USING (true);
CREATE POLICY n8n_rw_usage        ON chat_usage       FOR ALL    TO n8n_chat USING (true) WITH CHECK (true);
