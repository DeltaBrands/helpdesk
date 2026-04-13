frappe.pages['ai-ticket-assist'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'AI Ticket Assist',
		single_column: true
	});

	// Unified AI Hub nav
	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	const ticketField = page.add_field({
		fieldname: 'ticket',
		label: 'Ticket',
		fieldtype: 'Link',
		options: 'HD Ticket',
		change() {
			const v = ticketField.get_value();
			if (v) loadTicket(v);
		}
	});

	$(wrapper).find('.layout-main-section').html(`
		<div id="ai-assist-content" style="padding: 20px;">
			<div class="text-muted text-center" style="padding: 60px;">
				<p>Yukaridan bir ticket secin veya URL'e <code>?ticket=XXX</code> ekleyin.</p>
			</div>
		</div>
	`);

	// Auto-load from URL param
	const urlTicket = frappe.utils.get_url_arg('ticket');
	if (urlTicket) {
		ticketField.set_value(urlTicket);
		loadTicket(urlTicket);
	}

	window.__ai_assist_page = page;
};

const AI_ACTIONS = [
	{ key: 'sentiment', label: '😊 Duygu Analizi', method: 'helpdesk.llm_advanced.analyze_sentiment', icon: '😊' },
	{ key: 'routing', label: '🎯 Akilli Yonlendirme', method: 'helpdesk.llm_advanced.suggest_routing', icon: '🎯' },
	{ key: 'similar', label: '🔍 Benzer Ticket\'lar', method: 'helpdesk.llm_advanced.find_similar_tickets', icon: '🔍' },
	{ key: 'root_cause', label: '🧠 Kok Neden Analizi', method: 'helpdesk.llm_advanced.suggest_root_cause', icon: '🧠' },
	{ key: 'draft', label: '✍️ Yanit Taslagi', method: 'helpdesk.llm_advanced.draft_response', icon: '✍️' },
	{ key: 'kb', label: '📚 KB Makale Uret', method: 'helpdesk.llm_advanced.generate_kb_article', icon: '📚' },
];

function loadTicket(ticketName) {
	const html = `
	<style>
		.aia { max-width: 1200px; }
		.aia-header { background: linear-gradient(135deg,#eef2ff,#f0f9ff); border-radius:8px;
		              padding:16px 20px; margin-bottom:16px; border:1px solid #e2e8f0; }
		.aia-header h2 { margin:0 0 4px; font-size:18px; color:#1e293b; }
		.aia-header .sub { color:#64748b; font-size:12px; }
		.aia-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:14px; }
		.aia-card { background:white; border:1px solid #e2e8f0; border-radius:8px; padding:16px; }
		.aia-card h4 { margin:0 0 10px; font-size:13px; color:#475569; font-weight:600;
		                display:flex; justify-content:space-between; align-items:center; }
		.aia-card .body { font-size:12px; color:#334155; line-height:1.5; min-height:60px;
		                   max-height:280px; overflow:auto; }
		.aia-card .body pre { background:#f8fafc; padding:10px; border-radius:4px; font-size:11px;
		                       white-space:pre-wrap; max-height:240px; overflow:auto; }
		.aia-card button { font-size:11px !important; padding:3px 10px !important; }
		.aia-run-all { margin-bottom:14px; }
		.aia-meta { display:flex; gap:16px; flex-wrap:wrap; font-size:11px; color:#64748b; }
		.aia-meta span strong { color:#1e293b; }
	</style>

	<div class="aia">
		<div class="aia-header">
			<h2>🤖 AI Assist — <a href="/helpdesk/tickets/${ticketName}" style="color:#3b82f6;">${ticketName}</a></h2>
			<div class="sub" id="aia-subject">Yukleniyor...</div>
			<div class="aia-meta" id="aia-meta" style="margin-top:8px;"></div>
		</div>

		<div class="aia-run-all">
			<button class="btn btn-primary btn-sm" id="aia-run-all">⚡ Tum AI Ozelliklerini Calistir</button>
			<button class="btn btn-default btn-sm" id="aia-open-ticket">📂 Ticket'i Helpdesk'te Ac</button>
		</div>

		<div class="aia-grid" id="aia-cards">
			${AI_ACTIONS.map(a => `
				<div class="aia-card" data-key="${a.key}">
					<h4>
						<span>${a.label}</span>
						<button class="btn btn-xs btn-default aia-run" data-method="${a.method}" data-key="${a.key}">Calistir</button>
					</h4>
					<div class="body"><em style="color:#94a3b8;">Henuz calistirilmadi</em></div>
				</div>
			`).join('')}
		</div>
	</div>
	`;

	$('#ai-assist-content').html(html);

	// Load ticket meta
	frappe.db.get_doc('HD Ticket', ticketName).then(t => {
		$('#aia-subject').text(t.subject || '-');
		$('#aia-meta').html(`
			<span><strong>Durum:</strong> ${frappe.utils.escape_html(t.status || '-')}</span>
			<span><strong>Oncelik:</strong> ${frappe.utils.escape_html(t.priority || '-')}</span>
			<span><strong>Takim:</strong> ${frappe.utils.escape_html(t.agent_group || '-')}</span>
			<span><strong>Musteri:</strong> ${frappe.utils.escape_html(t.customer || '-')}</span>
		`);
	}).catch(() => {
		$('#aia-subject').html('<span style="color:#dc2626;">Ticket bulunamadi</span>');
	});

	$('.aia-run').on('click', function() {
		const method = $(this).data('method');
		const key = $(this).data('key');
		runAiAction(ticketName, method, key);
	});

	$('#aia-run-all').on('click', () => {
		AI_ACTIONS.forEach(a => runAiAction(ticketName, a.method, a.key));
	});

	$('#aia-open-ticket').on('click', () => {
		window.open('/helpdesk/tickets/' + ticketName, '_blank');
	});
}

function runAiAction(ticketName, method, key) {
	const $card = $(`.aia-card[data-key="${key}"] .body`);
	$card.html('<div class="text-muted"><i class="fa fa-spinner fa-spin"></i> Calistiriliyor...</div>');

	frappe.call({
		method: method,
		args: { ticket_name: ticketName },
		callback: function(r) {
			if (!r.message) {
				$card.html('<em style="color:#94a3b8;">Sonuc bos</em>');
				return;
			}
			renderResult($card, key, r.message);
		},
		error: function(r) {
			$card.html(`<div style="color:#dc2626;">Hata: ${frappe.utils.escape_html((r && r.message) || 'Bilinmeyen')}</div>`);
		}
	});
}

function renderResult($card, key, result) {
	if (result.error) {
		$card.html(`<div style="color:#dc2626;">⚠️ ${frappe.utils.escape_html(result.error)}</div>`);
		return;
	}

	// Type-specific rendering
	if (key === 'sentiment') {
		const s = result.sentiment || result;
		const emoji = (s.label || '').toLowerCase().includes('negative') ? '😠' :
		              (s.label || '').toLowerCase().includes('positive') ? '😊' : '😐';
		$card.html(`
			<div style="font-size:14px;">${emoji} <strong>${frappe.utils.escape_html(s.label || '-')}</strong></div>
			<div style="color:#64748b;margin-top:4px;">Skor: ${s.score !== undefined ? s.score : '-'}</div>
			${s.reasoning ? `<div style="margin-top:8px;">${frappe.utils.escape_html(s.reasoning)}</div>` : ''}
		`);
	} else if (key === 'routing') {
		$card.html(`
			<div><strong>Onerilen takim:</strong> ${frappe.utils.escape_html(result.suggested_team || result.team || '-')}</div>
			${result.reasoning ? `<div style="margin-top:6px;color:#64748b;">${frappe.utils.escape_html(result.reasoning)}</div>` : ''}
		`);
	} else if (key === 'similar') {
		const items = result.similar_tickets || result.tickets || [];
		if (!items.length) { $card.html('<em>Benzer ticket bulunamadi</em>'); return; }
		$card.html('<ul style="padding-left:16px;margin:0;">' + items.slice(0, 5).map(t => `
			<li><a href="/helpdesk/tickets/${t.name || t.ticket}" target="_blank">${t.name || t.ticket}</a>
			    ${t.subject ? ' — ' + frappe.utils.escape_html(t.subject).substring(0, 80) : ''}
			    ${t.similarity ? ` <span style="color:#64748b;">(${(t.similarity * 100).toFixed(0)}%)</span>` : ''}
			</li>`).join('') + '</ul>');
	} else if (key === 'draft') {
		const text = result.draft || result.response || result.text || '';
		$card.html(`<pre>${frappe.utils.escape_html(text)}</pre>
			<button class="btn btn-xs btn-primary" style="margin-top:8px;" onclick="navigator.clipboard.writeText(this.previousElementSibling.textContent);frappe.show_alert('Kopyalandi');">📋 Kopyala</button>`);
	} else {
		// Generic JSON render
		$card.html(`<pre>${frappe.utils.escape_html(JSON.stringify(result, null, 2))}</pre>`);
	}
}
