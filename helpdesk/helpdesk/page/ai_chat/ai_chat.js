frappe.pages['ai-chat'].on_page_load = function(wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'AI Chat',
		single_column: true
	});

	page.set_primary_action('Yeni Sohbet', () => openCreateSessionDialog(), 'add');

	// Standard AI Hub navigation
	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('🤖 AI Ticket Assist', () => window.location.href = '/app/ai-ticket-assist');
	page.add_menu_item('📝 Prompt Library', () => window.location.href = '/app/ai-prompt-library');
	page.add_menu_item('🛠️ Agent Builder', () => window.location.href = '/app/ai-agent-builder');
	page.add_menu_item('📚 Knowledge Base', () => window.location.href = '/app/ai-knowledge-base');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(shell());
	bindEvents();
	loadSessions();
};

// ---- Helpers ----
function esc(s) {
	return frappe.utils.escape_html(String(s == null ? '' : s));
}

// Safe multiline render: escape HTML, then preserve newlines and fence code blocks.
function renderSafe(text) {
	const safe = esc(text || '');
	// Convert ```code``` blocks to <pre>...</pre>
	const withCode = safe.replace(/```([\s\S]*?)```/g, (_, code) => `<pre class="chat-code">${code}</pre>`);
	// Preserve single newlines outside <pre>
	return withCode.replace(/\n/g, '<br>');
}

// ---- State ----
let STATE = {
	currentSession: null,
	sessions: [],
	sending: false,
	userAtBottom: true,
};

function shell() {
	return `
	<style>
		.chat-root { display:flex; height:calc(100vh - 140px); background:#f8fafc; }
		.chat-sidebar { width:280px; min-width:280px; background:#fff; border-right:1px solid #e2e8f0;
		                display:flex; flex-direction:column; }
		.chat-sidebar-head { padding:14px; border-bottom:1px solid #e2e8f0; }
		.chat-new-btn { width:100%; }
		.chat-session-list { flex:1; overflow-y:auto; padding:8px; }
		.chat-session-item { padding:10px 12px; border-radius:8px; cursor:pointer; margin-bottom:4px;
		                      border:1px solid transparent; position:relative; }
		.chat-session-item:hover { background:#f1f5f9; }
		.chat-session-item.active { background:#dbeafe; border-color:#3b82f6; }
		.chat-session-title { font-size:13px; font-weight:600; color:#1e293b;
		                       white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
		.chat-session-meta { font-size:11px; color:#64748b; margin-top:3px; }
		.chat-session-actions { position:absolute; right:6px; top:8px; display:none; gap:4px; }
		.chat-session-item:hover .chat-session-actions { display:flex; }
		.chat-session-actions .icon-btn { background:#fff; border:1px solid #e2e8f0; border-radius:4px;
		                                    padding:2px 6px; font-size:11px; cursor:pointer; }
		.chat-main { flex:1; display:flex; flex-direction:column; background:#f8fafc; }
		.chat-header { padding:14px 20px; background:#fff; border-bottom:1px solid #e2e8f0;
		                display:flex; align-items:center; gap:12px; }
		.chat-header-title { flex:1; font-size:16px; font-weight:600; color:#1e293b; cursor:pointer; }
		.chat-header-title input { border:1px solid #3b82f6; border-radius:4px; padding:4px 8px;
		                            font-size:16px; font-weight:600; width:100%; }
		.chat-indicators { display:flex; gap:6px; }
		.chat-indicator { font-size:11px; padding:3px 8px; border-radius:10px;
		                   background:#f1f5f9; color:#475569; font-weight:500; }
		.chat-indicator.agent { background:#dbeafe; color:#1e40af; }
		.chat-indicator.kb { background:#dcfce7; color:#166534; }
		.chat-messages { flex:1; overflow-y:auto; padding:20px; }
		.chat-msg { display:flex; margin-bottom:16px; }
		.chat-msg.user { justify-content:flex-end; }
		.chat-msg.system { justify-content:center; }
		.chat-bubble { max-width:70%; padding:10px 14px; border-radius:12px; font-size:14px;
		                line-height:1.5; word-wrap:break-word; }
		.chat-msg.user .chat-bubble { background:#3b82f6; color:#fff; border-bottom-right-radius:4px; }
		.chat-msg.assistant .chat-bubble { background:#fff; color:#1e293b; border:1px solid #e2e8f0;
		                                    border-bottom-left-radius:4px; }
		.chat-msg.system .chat-bubble { background:#f1f5f9; color:#64748b; font-size:11px;
		                                 max-width:90%; text-align:center; }
		.chat-msg.assistant .chat-bubble.error { background:#fee2e2; color:#991b1b; border-color:#fecaca; }
		.chat-code { background:#0f172a; color:#e2e8f0; padding:10px 12px; border-radius:6px;
		              font-family:monospace; font-size:12px; overflow-x:auto; margin:6px 0;
		              white-space:pre; }
		.chat-meta { font-size:10px; color:#94a3b8; margin-top:4px; }
		.chat-sources { margin-top:6px; font-size:11px; }
		.chat-source-chip { display:inline-block; background:#f1f5f9; color:#475569; padding:2px 7px;
		                      border-radius:4px; margin:2px; }
		.chat-toolcalls { margin-top:6px; font-size:11px; color:#64748b; }
		.chat-toolcalls summary { cursor:pointer; font-weight:600; }
		.chat-input-wrap { padding:14px 20px; background:#fff; border-top:1px solid #e2e8f0; }
		.chat-input-row { display:flex; gap:10px; align-items:flex-end; }
		.chat-input { flex:1; border:1px solid #e2e8f0; border-radius:10px; padding:10px 12px;
		               font-size:14px; resize:none; max-height:150px; min-height:42px; font-family:inherit; }
		.chat-input:focus { outline:none; border-color:#3b82f6; box-shadow:0 0 0 2px rgba(59,130,246,0.15); }
		.chat-send-btn { padding:10px 20px; }
		.chat-char-count { font-size:11px; color:#94a3b8; text-align:right; margin-top:4px; }
		.chat-empty { flex:1; display:flex; align-items:center; justify-content:center;
		               color:#94a3b8; font-size:14px; text-align:center; padding:40px; }
		.chat-shimmer { display:inline-block; padding:10px 14px; background:#fff;
		                 border:1px solid #e2e8f0; border-radius:12px; }
		.chat-shimmer::after { content:'·'; animation:shimmer 1s infinite; }
		@keyframes shimmer { 0%{content:'·'} 33%{content:'··'} 66%{content:'···'} 100%{content:'·'} }
	</style>
	<div class="chat-root">
		<div class="chat-sidebar">
			<div class="chat-sidebar-head">
				<button class="btn btn-primary btn-sm chat-new-btn" id="chat-new-btn">+ Yeni Sohbet</button>
			</div>
			<div class="chat-session-list" id="chat-session-list">
				<div style="text-align:center;padding:20px;color:#94a3b8;font-size:12px;">Yukleniyor...</div>
			</div>
		</div>
		<div class="chat-main" id="chat-main">
			<div class="chat-empty" id="chat-empty">
				Bir oturum secin veya yeni sohbet baslatin.
			</div>
		</div>
	</div>
	`;
}

function bindEvents() {
	$(document).off('click.chatnew').on('click.chatnew', '#chat-new-btn', openCreateSessionDialog);
	$(document).off('click.chatsel').on('click.chatsel', '.chat-session-item', function(e) {
		if ($(e.target).closest('.chat-session-actions').length) return;
		const name = $(this).data('name');
		selectSession(name);
	});
	$(document).off('click.chatrename').on('click.chatrename', '.chat-session-item .rename-btn', function(e) {
		e.stopPropagation();
		const name = $(this).closest('.chat-session-item').data('name');
		doRename(name);
	});
	$(document).off('click.chatarchive').on('click.chatarchive', '.chat-session-item .archive-btn', function(e) {
		e.stopPropagation();
		const name = $(this).closest('.chat-session-item').data('name');
		doArchive(name);
	});
}

// ---- Session list ----
function loadSessions() {
	frappe.call({
		method: 'helpdesk.chat.api.list_sessions',
		args: { archived: 0, limit: 100 },
		callback: (r) => {
			STATE.sessions = r.message || [];
			renderSessionList();
		}
	});
}

function renderSessionList() {
	const $list = $('#chat-session-list');
	if (!STATE.sessions.length) {
		$list.html('<div style="text-align:center;padding:20px;color:#94a3b8;font-size:12px;">Henuz sohbet yok</div>');
		return;
	}
	const html = STATE.sessions.map(s => {
		const active = STATE.currentSession && STATE.currentSession.name === s.name ? 'active' : '';
		return `
		<div class="chat-session-item ${active}" data-name="${esc(s.name)}">
			<div class="chat-session-title">${esc(s.session_title || 'Yeni Sohbet')}</div>
			<div class="chat-session-meta">${esc(s.total_messages || 0)} mesaj · ${esc(s.last_message_at || s.modified || '')}</div>
			<div class="chat-session-actions">
				<button class="icon-btn rename-btn" title="Yeniden adlandir">✎</button>
				<button class="icon-btn archive-btn" title="Arsivle">×</button>
			</div>
		</div>`;
	}).join('');
	$list.html(html);
}

function doRename(name) {
	const session = STATE.sessions.find(s => s.name === name);
	frappe.prompt(
		{ fieldname: 'title', fieldtype: 'Data', label: 'Yeni Baslik', reqd: 1, default: session ? session.session_title : '' },
		(values) => {
			frappe.call({
				method: 'helpdesk.chat.api.rename_session',
				args: { session_name: name, new_title: values.title },
				callback: () => { loadSessions(); if (STATE.currentSession && STATE.currentSession.name === name) { STATE.currentSession.session_title = values.title; renderHeader(); } }
			});
		},
		'Oturumu Yeniden Adlandir', 'Kaydet'
	);
}

function doArchive(name) {
	frappe.confirm('Bu oturum arsivlensin mi?', () => {
		frappe.call({
			method: 'helpdesk.chat.api.delete_session',
			args: { session_name: name },
			callback: () => {
				if (STATE.currentSession && STATE.currentSession.name === name) {
					STATE.currentSession = null;
					$('#chat-main').html('<div class="chat-empty">Bir oturum secin veya yeni sohbet baslatin.</div>');
				}
				loadSessions();
			}
		});
	});
}

// ---- Create session modal ----
function openCreateSessionDialog() {
	const d = new frappe.ui.Dialog({
		title: 'Yeni Sohbet',
		fields: [
			{ fieldname: 'session_title', fieldtype: 'Data', label: 'Baslik (opsiyonel)' },
			{ fieldname: 'agent', fieldtype: 'Link', label: 'Agent (opsiyonel)', options: 'HD AI Agent' },
			{ fieldname: 'kb', fieldtype: 'Link', label: 'Knowledge Base (opsiyonel)', options: 'HD Knowledge Base' },
			{ fieldname: 'model', fieldtype: 'Select', label: 'Model', default: 'gemini-2.5-flash',
			  options: 'gemini-2.5-flash\ngemini-2.5-pro' },
			{ fieldname: 'system_prompt', fieldtype: 'Small Text', label: 'System Prompt (opsiyonel)' },
		],
		primary_action_label: 'Olustur',
		primary_action(values) {
			frappe.call({
				method: 'helpdesk.chat.api.create_session',
				args: values,
				callback: (r) => {
					if (r.message && r.message.name) {
						d.hide();
						loadSessions();
						selectSession(r.message.name);
					}
				}
			});
		}
	});
	d.show();
}

// ---- Selected session rendering ----
function selectSession(name) {
	frappe.call({
		method: 'helpdesk.chat.api.get_session',
		args: { session_name: name },
		callback: (r) => {
			if (!r.message) return;
			STATE.currentSession = r.message.session;
			STATE.currentSession.messages = r.message.messages || [];
			renderSessionList();
			renderMain();
		}
	});
}

function renderMain() {
	const s = STATE.currentSession;
	if (!s) return;
	const html = `
		<div class="chat-header">
			<div class="chat-header-title" id="chat-header-title">${esc(s.session_title || 'Yeni Sohbet')}</div>
			<div class="chat-indicators">
				${s.agent ? `<span class="chat-indicator agent">🛠️ ${esc(s.agent)}</span>` : ''}
				${s.kb ? `<span class="chat-indicator kb">📚 ${esc(s.kb)}</span>` : ''}
				<span class="chat-indicator">${esc(s.model || 'gemini-2.5-flash')}</span>
			</div>
		</div>
		<div class="chat-messages" id="chat-messages"></div>
		<div class="chat-input-wrap">
			<div class="chat-input-row">
				<textarea class="chat-input" id="chat-input" placeholder="Mesajinizi yazin... (Shift+Enter: yeni satir)" rows="1"></textarea>
				<button class="btn btn-primary chat-send-btn" id="chat-send-btn">Gonder</button>
			</div>
			<div class="chat-char-count" id="chat-char-count">0 / 4000</div>
		</div>
	`;
	$('#chat-main').html(html);
	bindChatMain();
	renderMessages();
}

function bindChatMain() {
	const $input = $('#chat-input');
	$input.on('input', function() {
		this.style.height = 'auto';
		this.style.height = Math.min(this.scrollHeight, 150) + 'px';
		const len = this.value.length;
		$('#chat-char-count').text(len + ' / 4000');
	});
	$input.on('keydown', function(e) {
		if (e.key === 'Enter' && !e.shiftKey) {
			e.preventDefault();
			sendMessage();
		}
	});
	$('#chat-send-btn').on('click', sendMessage);

	// Track scroll position
	$('#chat-messages').on('scroll', function() {
		const el = this;
		STATE.userAtBottom = (el.scrollHeight - el.scrollTop - el.clientHeight) < 60;
	});

	// Inline rename on title click
	$('#chat-header-title').on('click', function() {
		const current = STATE.currentSession.session_title || '';
		const $inp = $(`<input type="text" value="${esc(current)}">`);
		$(this).html($inp);
		$inp.focus().select();
		$inp.on('blur keydown', function(e) {
			if (e.type === 'keydown' && e.key !== 'Enter' && e.key !== 'Escape') return;
			if (e.type === 'keydown' && e.key === 'Escape') { renderHeader(); return; }
			const nt = $(this).val().trim();
			if (nt && nt !== current) {
				frappe.call({
					method: 'helpdesk.chat.api.rename_session',
					args: { session_name: STATE.currentSession.name, new_title: nt },
					callback: () => {
						STATE.currentSession.session_title = nt;
						renderHeader();
						loadSessions();
					}
				});
			} else {
				renderHeader();
			}
		});
	});
}

function renderHeader() {
	const s = STATE.currentSession;
	if (!s) return;
	$('#chat-header-title').html(esc(s.session_title || 'Yeni Sohbet'));
}

function renderMessages() {
	const s = STATE.currentSession;
	if (!s) return;
	const msgs = s.messages || [];
	const html = msgs.map(renderMessageHtml).join('');
	$('#chat-messages').html(html || '<div class="chat-empty">Henuz mesaj yok. Ilk mesajinizi yazin.</div>');
	scrollToBottomIfNeeded(true);
}

function renderMessageHtml(m) {
	const role = m.role || 'assistant';
	const isError = !!m.error;
	let sources = [];
	let toolCalls = [];
	try {
		if (m.meta_json) {
			const meta = JSON.parse(m.meta_json);
			if (Array.isArray(meta.sources)) sources = meta.sources;
		}
	} catch (e) {}
	try {
		if (m.tool_calls_json) toolCalls = JSON.parse(m.tool_calls_json) || [];
	} catch (e) {}

	const bubble = `
		<div class="chat-bubble ${isError ? 'error' : ''}">
			${renderSafe(m.content)}
			${sources.length ? `<div class="chat-sources">${sources.map(sr =>
				`<span class="chat-source-chip">${esc(sr.source_type || '')}/${esc(sr.source_id || '')}</span>`
			).join('')}</div>` : ''}
			${toolCalls.length ? `<details class="chat-toolcalls"><summary>${esc(toolCalls.length)} tool call</summary><pre class="chat-code">${esc(JSON.stringify(toolCalls, null, 2))}</pre></details>` : ''}
			${(m.tokens_total || m.duration_ms) ? `<div class="chat-meta">${esc(m.tokens_total || 0)} tok · ${esc(m.duration_ms || 0)}ms</div>` : ''}
		</div>
	`;
	return `<div class="chat-msg ${esc(role)}">${bubble}</div>`;
}

function scrollToBottomIfNeeded(force) {
	const el = document.getElementById('chat-messages');
	if (!el) return;
	if (force || STATE.userAtBottom) {
		el.scrollTop = el.scrollHeight;
	}
}

function sendMessage() {
	if (STATE.sending) return;
	const s = STATE.currentSession;
	if (!s) return;
	const $input = $('#chat-input');
	const text = ($input.val() || '').trim();
	if (!text) return;
	if (text.length > 4000) {
		frappe.show_alert({ message: 'Mesaj cok uzun (max 4000)', indicator: 'red' });
		return;
	}

	STATE.sending = true;
	$('#chat-send-btn').prop('disabled', true).text('...');
	$input.prop('disabled', true);

	// Optimistically append user message
	s.messages.push({ role: 'user', content: text });
	// Shimmer placeholder
	const shimmerId = 'shimmer-' + Date.now();
	s.messages.push({ role: 'assistant', content: '', _shimmer: shimmerId });
	renderMessagesWithShimmer(shimmerId);

	$input.val('').css('height', '42px');
	$('#chat-char-count').text('0 / 4000');

	frappe.call({
		method: 'helpdesk.chat.api.send_message',
		args: { session_name: s.name, content: text },
		callback: (r) => {
			STATE.sending = false;
			$('#chat-send-btn').prop('disabled', false).text('Gonder');
			$input.prop('disabled', false).focus();
			// Refresh from server to get persisted IDs + metadata
			selectSession(s.name);
			loadSessions();
			if (r.message && r.message.error) {
				frappe.show_alert({ message: 'Hata: ' + (r.message.error || '').substring(0, 120), indicator: 'red' });
			}
		},
		error: () => {
			STATE.sending = false;
			$('#chat-send-btn').prop('disabled', false).text('Gonder');
			$input.prop('disabled', false);
			// Remove shimmer
			s.messages = s.messages.filter(m => !m._shimmer);
			renderMessages();
			frappe.show_alert({ message: 'Istek basarisiz', indicator: 'red' });
		}
	});
}

function renderMessagesWithShimmer(shimmerId) {
	const s = STATE.currentSession;
	const html = (s.messages || []).map(m => {
		if (m._shimmer) {
			return `<div class="chat-msg assistant"><div class="chat-shimmer">Dusunuluyor</div></div>`;
		}
		return renderMessageHtml(m);
	}).join('');
	$('#chat-messages').html(html);
	scrollToBottomIfNeeded(true);
}
