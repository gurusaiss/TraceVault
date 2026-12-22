export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'admin' | 'engineer' | 'viewer';
  is_active: boolean;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  file_ext: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  document_type: string;
  project_code?: string | null;
  drawing_number?: string | null;
  revision?: string | null;
  page_count: number;
  chunk_count: number;
  table_count: number;
  figure_count: number;
  status: 'queued' | 'processing' | 'indexed' | 'failed';
  processing_version: number;
  ocr_used: boolean;
  ocr_pages_count: number;
  avg_ocr_confidence?: number | null;
  error_message?: string | null;
  metadata_json: Record<string, any>;
  detected_tags_json: string[];
  created_at: string;
  updated_at: string;
}

export interface Citation {
  citation_id: number;
  chunk_id: string;
  document_id: string;
  filename: string;
  document_type: string;
  page_number: number;
  section_heading?: string | null;
  subsection?: string | null;
  slide_number?: number | null;
  sheet_name?: string | null;
  cell_range?: string | null;
  table_id?: string | null;
  figure_id?: string | null;
  extraction_method: string;
  ocr_confidence?: number | null;
  snippet: string;
  relevance_score: number;
  retrieval_channels: string[];
  verified: boolean;
}

export interface StructuredAnswer {
  answer: string;
  supporting_evidence: Array<{ source_id: number; excerpt: string }>;
  citations: Citation[];
  evidence_status: string;
  limitations: string[];
  conflicts_detected: string[];
  provider_mode: string;
  retrieval_mode: string;
  latency_ms: number;
  query_tags_detected: string[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  evidence_status?: string | null;
  structured?: StructuredAnswer | null;
  citations?: Citation[];
  created_at: string;
}

export interface ConversationItem {
  id: string;
  title: string;
  filter_json: Record<string, any>;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ProcessingJob {
  id: string;
  document_id: string;
  filename?: string | null;
  status: 'queued' | 'processing' | 'completed' | 'failed';
  stage: string;
  progress_pct: number;
  pages_processed: number;
  total_pages: number;
  ocr_pages: number;
  error_message?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  duration_ms?: number | null;
  log_json: Array<{ ts: string; msg: string }>;
  created_at: string;
}

export interface DashboardStats {
  kpis: {
    total_documents: number;
    indexed_documents: number;
    processing_documents: number;
    failed_documents: number;
    total_pages: number;
    total_chunks: number;
    total_tables: number;
    total_figures: number;
    ocr_pages: number;
    storage_mb: number;
    total_conversations: number;
    avg_processing_ms: number;
  };
  kb_status: string;
  documents_by_type: Record<string, number>;
  recent_activity: Array<{
    id: string;
    action: string;
    resource_type: string;
    resource_id: string;
    detail: Record<string, any>;
    created_at: string;
  }>;
}

export interface ExplorerData {
  document: Record<string, any>;
  pages: Array<{
    id: string;
    page_number: number;
    label: string;
    section_heading?: string | null;
    text_content: string;
    extraction_method: string;
    ocr_confidence?: number | null;
    is_scanned: boolean;
    sheet_name?: string | null;
    slide_number?: number | null;
  }>;
  tables: Array<{
    id: string;
    page_number: number;
    table_ref: string;
    title?: string | null;
    sheet_name?: string | null;
    cell_range?: string | null;
    headers: string[];
    rows: string[][];
    formulas: Array<{ cell: string; formula: string; value: string }>;
    markdown: string;
  }>;
  figures: Array<{
    id: string;
    page_number: number;
    figure_ref: string;
    mime_type: string;
    width?: number | null;
    height?: number | null;
    caption?: string | null;
    ocr_text?: string | null;
    detected_tags: string[];
    image_url: string;
  }>;
  chunks: Array<{
    id: string;
    chunk_index: number;
    content_type: string;
    page_number: number;
    section_heading?: string | null;
    sheet_name?: string | null;
    cell_range?: string | null;
    table_id?: string | null;
    extraction_method: string;
    ocr_confidence?: number | null;
    engineering_tags: string[];
    content: string;
  }>;
}
