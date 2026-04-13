frappe.pages['ai-prompt-library'].on_page_load = function(wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'AI Prompt Library',
		single_column: true
	});

	page.set_primary_action('Yeni Sablon', () => {
		frappe.new_doc('HD AI Prompt Template');
	}, 'add');

	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('🤖 AI Ticket Assist', () => window.location.href = '/app/ai-ticket-assist');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(`
		<style>
			.pl-wrap { display:grid; grid-template-columns: 360px 1fr; gap:16px; padding:16px; max-width:1400px; }
			.pl-panel { background:#fff; border:1px solid #e2e8f0; border-radius:8px; padding:14px; }
			.pl-filters { display:flex; gap:8px; margin-bottom:12px; }
			.pl-filters select, .pl-filters input { flex:1; padding:6px 10px; border:1px solid #cbd5e1; border-radius:6px; font-size:12px; }
			.pl-list { max-height: 70vh; overflow-y:auto; display:flex; flex-direction:column; gap:8px; }
			.pl-card { border:1px solid #e2e8f0; border-radius:6px; padding:10px 12px; cursor:pointer; transition:all .15s; }
			.pl-card:hover { border-color:#3b82f6; background:#f8fafc; }
			.pl-card.active { border-color:#3b82f6; background:#eff6ff; }
			.pl-card .name { font-weight:600; font-size:13px; color:#1e293b; }
			.pl-card .desc { font-size:11px; color:#64748b; margin-top:4px; line-height:1.4; }
			.pl-card .meta { display:flex; gap:6px; align-items:center; margin-top:6px; }
			.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:10px; font-weight:600; background:#dbeafe; color:#1e40af; }
			.badge-cat { background:#ede9fe; color:#5b21b6; }
			.badge-use { background:#dcfce7; color:#166534; }
			.pl-detail h4 { font-size:13px; color:#475569; text-transform:uppercase; letter-spacing:.4px; margin:14px 0 6px; }
			.pl-detail pre { background:#f1f5f9; padding:10px; border-radius:6px; font-size:11px; max-height:200px; overflow:auto; white-space:pre-wrap; word-break:break-word; }
			.pl-test-input { width:100%; padding:6px 8px; border:1px solid #cbd5e1; border-radius:6px; font-size:12px; margin-bottom:8px; }
			.pl-result { margin-top:12px; padding:12px; background:#f8fafc; border-radius:6px; font-size:12px; }
			.pl-empty { text-align:center; color:#94a3b8; padding:40px; font-size:13px; }
			.pl-meta-row { display:flex; gap:12px; font-size:11px; color:#64748b; margin-top:4px; }
		</style>
		<div class="pl-wrap">
			<div class="pl-panel">
				<div class="pl-filters">
					<select id="pl-cat">
						<option value="">Tum Kategoriler</option>
						<option>Classification</option>
						<option>Summarization</option>
						<option>Extraction</option>
						<option>Analysis</option>
						<option>QA</option>
						<option>Generation</option>
						<option>Routing</option>
						<option>Sentiment</option>
						<option>Custom</option>
					</select>
					<input type="text" id="pl-search" placeholder="Ara..." />
				</div>
				<div id="pl-list" class="pl-list">
					<div class="pl-empty">Yukleniyor...</div>
				</div>
			</div>
			<div class="pl-panel pl-detail" id="pl-detail">
				<div class="pl-empty">Sol panelden bir sablon secin</div>
			</div>
		</div>
	`);

	let currentTemplate = null;

	function escapeHtml(s) {
		return frappe.utils.escape_html(s == null ? '' : String(s));
	}

	function loadList() {
		const cat = $('#pl-cat').val();
		const search = $('#pl-search').val();
		frappe.call({
			method: 'helpdesk.llm_prompt_library.list_templates',
			args: { category: cat || null, search: search || null },
			callback: (r) => renderList(r.message || [])
		});
	}

	function renderList(rows) {
		if (!rows.length) {
			$('#pl-list').html('<div class="pl-empty">Sablon bulunamadi</div>');
			return;
		}
		const html = rows.map(t => `
			<div class="pl-card" data-name="${escapeHtml(t.name)}">
				<div class="name">${escapeHtml(t.template_name)}</div>
				<div class="meta">
					<span class="badge badge-cat">${escapeHtml(t.category)}</span>
					<span class="badge badge-use">${t.usage_count || 0} kullanim</span>
					${t.enabled ? '' : '<span class="badge" style="background:#fee2e2;color:#991b1b;">Pasif</span>'}
				</div>
				${t.description ? `<div class="desc">${escapeHtml(String(t.description).substring(0, 120))}</div>` : ''}
			</div>
		`).join('');
		$('#pl-list').html(html);
		$('.pl-card').on('click', function() {
			const name = $(this).data('name');
			$('.pl-card').removeClass('active');
			$(this).addClass('active');
			loadDetail(name);
		});
	}

	function loadDetail(name) {
		frappe.call({
			method: 'helpdesk.llm_prompt_library.get_template',
			args: { name },
			callback: (r) => {
				currentTemplate = r.message;
				renderDetail(currentTemplate);
			}
		});
	}

	function parseVars(v) {
		if (!v) return [];
		try { const a = JSON.parse(v); return Array.isArray(a) ? a : []; } catch (e) { return []; }
	}

	function renderDetail(t) {
		if (!t) return;
		const vars = parseVars(t.variables);
		const inputs = vars.map(v => `
			<label style="font-size:11px;color:#475569;font-weight:600;">${escapeHtml(v)}</label>
			<input type="text" class="pl-test-input" data-var="${escapeHtml(v)}" placeholder="${escapeHtml(v)} degeri..." />
		`).join('');
		$('#pl-detail').html(`
			<div style="display:flex;justify-content:space-between;align-items:center;">
				<h3 style="margin:0;font-size:18px;">${escapeHtml(t.template_name)}</h3>
				<div>
					<span class="badge badge-cat">${escapeHtml(t.category)}</span>
					<span class="badge">${escapeHtml(t.model || '')}</span>
					<span class="badge">v${t.version || 1}</span>
				</div>
			</div>
			${t.description ? `<div style="color:#64748b;font-size:13px;margin-top:6px;">${escapeHtml(t.description)}</div>` : ''}
			<div class="pl-meta-row">
				<span>Kullanim: ${t.usage_count || 0}</span>
				<span>Format: ${escapeHtml(t.output_format || 'text')}</span>
				<span>Temp: ${t.temperature || 0}</span>
				<span>Max Tokens: ${t.max_tokens || 0}</span>
			</div>

			<h4>System Prompt</h4>
			<pre>${escapeHtml(t.system_prompt || '(yok)')}</pre>

			<h4>User Prompt Template</h4>
			<pre>${escapeHtml(t.user_prompt_template || '')}</pre>

			<h4>Degiskenler</h4>
			<div>${vars.length ? vars.map(v => `<span class="badge" style="margin-right:4px;">${escapeHtml(v)}</span>`).join('') : '<span style="color:#94a3b8;font-size:12px;">Yok</span>'}</div>

			<h4>Test</h4>
			<div id="pl-test-inputs">${inputs || '<div style="color:#94a3b8;font-size:12px;">Test icin degisken yok</div>'}</div>
			<button class="btn btn-primary btn-sm" id="pl-run">Calistir</button>
			<button class="btn btn-default btn-sm" id="pl-edit" style="margin-left:8px;">Duzenle</button>
			<div id="pl-result"></div>
		`);

		$('#pl-edit').on('click', () => frappe.set_route('Form', 'HD AI Prompt Template', t.name));
		$('#pl-run').on('click', () => runTest(t));
	}

	function runTest(t) {
		const ctx = {};
		$('.pl-test-input').each(function() {
			ctx[$(this).data('var')] = $(this).val();
		});
		const $r = $('#pl-result');
		$r.html('<div class="pl-result">Calistiriliyor... <i class="fa fa-spinner fa-spin"></i></div>');
		frappe.call({
			method: 'helpdesk.llm_prompt_library.test_template',
			args: { name: t.name, context: JSON.stringify(ctx) },
			callback: (r) => {
				const m = r.message || {};
				let html = '<div class="pl-result">';
				html += `<div style="font-size:11px;color:#64748b;margin-bottom:8px;">⏱ ${m.duration_ms || 0}ms · 🪙 ${m.tokens || 0} token</div>`;
				html += '<h4 style="margin-top:0;">Rendered System</h4>';
				html += `<pre>${escapeHtml((m.rendered && m.rendered.system) || '')}</pre>`;
				html += '<h4>Rendered User</h4>';
				html += `<pre>${escapeHtml((m.rendered && m.rendered.user) || '')}</pre>`;
				if (m.error) {
					html += '<h4 style="color:#dc2626;">Hata</h4>';
					html += `<pre style="color:#991b1b;">${escapeHtml(m.error)}</pre>`;
				} else {
					html += '<h4>LLM Yaniti</h4>';
					html += `<pre>${escapeHtml(m.response || '')}</pre>`;
				}
				html += '</div>';
				$r.html(html);
			},
			error: (e) => {
				$r.html(`<div class="pl-result" style="color:#dc2626;">Hata: ${escapeHtml((e && e.message) || 'bilinmeyen')}</div>`);
			}
		});
	}

	$('#pl-cat').on('change', loadList);
	let searchT;
	$('#pl-search').on('input', () => {
		clearTimeout(searchT);
		searchT = setTimeout(loadList, 300);
	});

	loadList();
};
