# Security and Privacy

## Implemented Controls
1. **Authentication & RBAC**: JWT (`HS256`) + `PBKDF2-HMAC-SHA256` (120,000 iterations) with `admin`, `engineer`, and `viewer` roles.
2. **Private Document Vault**: Original documents and extracted figures are stored outside any public static directory using UUID keys. All file streams require authentication.
3. **Upload Hardening**: Extension allowlist, size limits, non-empty validation, filename sanitization, path traversal checks, and binary magic-byte verification.
4. **No Secret Leakage**: API keys reside exclusively in backend environment variables (`.env`), never sent to the frontend.
5. **Audit Logging**: Logs registrations, logins, uploads, deletions, reprocessing, and AI queries with timestamps and client IPs.

## External AI Data Flow Warning
- **Local Mode (`LLM_PROVIDER=local`, `EMBEDDING_PROVIDER=local`)**: 100% offline. No document content leaves the host.
- **Ollama Mode**: 100% local/on-premise if running a local Ollama instance.
- **Google Gemini API**: Free tier inputs **may be used by Google to improve products**. Only enable Gemini for non-confidential documents or use a paid enterprise tier with zero-data-training terms.
