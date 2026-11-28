/**
 * Read the desktop authentication token.
 *
 * The token is injected into the webview by the Tauri launcher (an
 * initialization script) and is never served over HTTP (C-H1): the bridge
 * used to embed it in the served HTML, where any loopback client could
 * read it out of the page. Do not reintroduce a meta-tag or inline-script
 * delivery channel here.
 */
export function get_desktop_token() {
  return typeof window !== 'undefined' ? window.__CREWSAIDARR_TOKEN__ || '' : '';
}

/**
 * Append the token to an EventSource URL. EventSource cannot set request
 * headers, so the bridge's SSE routes accept the token as a ?token= query
 * parameter instead (see bridge.py SSE_PATHS). Only use this for the SSE
 * stream URLs, never for general fetch calls.
 */
export function event_source_url(path) {
  const token = get_desktop_token();
  if (!token) return path;
  const separator = path.includes('?') ? '&' : '?';
  return `${path}${separator}token=${encodeURIComponent(token)}`;
}
