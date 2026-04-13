frappe.pages['ai-agent-builder'].on_page_load = function(wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'AI Agent Builder',
		single_column: true
	});

	page.set_primary_action('Yeni Agent', () => {
		frappe.new_doc('HD AI Agent');
	}, 'add');

	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('🤖 AI Ticket Assist', () => window.location.href = '/app/ai-ticket-assist');
	page.add_menu_item('📝 Prompt Library', () => window.location.href = '/app/ai-prompt-library');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(`
		<style>
			.ab-wrap { display:grid; grid-template-columns: 250px 1fr 350px; gap:16px; padding:16px; max-width:1600px; }
			.ab-panel { background:#fff; border:1px solid #e2e8f0; border-radius:8px; padding:14px; }
			.ab-filters { display:flex; flex-direction:column; gap:6px; margin-bottom:12px; }
			.ab-filters select, .ab-filters input, .ab-test textarea, .ab-test input {
				padding:6px 10px; border:1px solid #cbd5e1; border-radius:6px; font-size:12px; font-family:inherit;
			}
			.ab-list { max-height:75vh; overflow-y:auto; display:flex; flex-direction:column; gap:8px; }
			.ab-item { border:1px solid #e2e8f0; border-radius:6px; padding:10px 12px; cursor:pointer; transition:all .15s; }
			.ab-item:hover { border-color:#3b82f6; background:#f8fafc; }
			.ab-item.active { border-color:#3b82f6; background:#eff6ff; }
			.ab-item .name { font-weight:600; font-size:13px; color:#1e293b; }
			.ab-item .meta { display:flex; gap:6px; align-items:center; margin-top:6px; font-size:10px; }
			.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:10px; font-weight:600; background:#dbeafe; color:#1e40af; }
			.badge-cat { background:#ede9fe; color:#5b21b6; }
			.badge-on  { background:#dcfce7; color:#166534; }
			.badge-off { background:#fee2e2; color:#991b1b; }
			.ab-detail h3 { margin:0 0 6px; font-size:16px; }
			.ab-detail .desc { color:#64748b; font-size:12px; margin-bottom:10px; }
			.ab-detail h4 { font-size:12px; color:#475569; text-transform:uppercase; letter-spacing:.4px; margin:14px 0 6px; }
			.ab-detail pre { background:#f1f5f9; padding:10px; border-radius:6px; font-size:11px; max-height:220px; overflow:auto; white-space:pre-wrap; word-break:break-word; }
			.ab-tool-group { margin-bottom:12px; }
			.ab-tool-group .gtitle { font-size:11px; color:#475569; text-transform:uppercase; font-weight:600; margin-bottom:6px; }
			.ab-chips { display:flex; flex-wrap:wrap; gap:6px; }
			.ab-chip { display:inline-flex; align-items:center; gap:6px; padding:5px 10px; border-radius:16px;
				border:1px solid #cbd5e1; background:#fff; font-size:11px; cursor:pointer; user-select:none; }
			.ab-chip.on { background:#eff6ff; border-color:#3b82f6; color:#1e40af; font-weight:600; }
			.ab-chip input { pointer-events:none; }
			.ab-test textarea { width:100%; min-height:80px; resize:vertical; }
			.ab-test .btn { margin-top:8px; }
			.ab-result { margin-top:12px; padding:12px; background:#f8fafc; border-radius:6px; font-size:12px; }
			.ab-result .status-ok { color:#166534; font-weight:600; }
			.ab-result .status-err { color:#991b1b; font-weight:600; }
			.ab-trace details { margin-top:6px; background:#fff; border:1px solid #e2e8f0; border-radius:4px; padding:6px; }
			.ab-trace summary { cursor:pointer; font-weight:600; font-size:11px; }
			.ab-empty { text-align:center; color:#94a3b8; padding:40px; font-size:13px; }
		</style>
		<div class="ab-wrap">
			<div class="ab-panel">
				<div class="ab-filters">
					<select id="ab-cat">
						<option value="">Tum Kategoriler</option>
						<option>Ticket</option><option>Document</option><option>General</option>
						<option>Research</option><option>QA</option><option>Custom</option>
					</select>
					<input type="text" id="ab-search" placeholder="Ara..." />
				</div>
				<div id="ab-list" class="ab-list"><div class="ab-empty">Yukleniyor...</div></div>
			</div>
			<div class="ab-panel ab-detail" id="ab-detail">
				<div class="ab-empty">Soldan bir agent secin</div>
			</div>
			<div class="ab-panel ab-test" id="ab-test">
				<h4 style="margin-top:0">Test Calistirma</h4>
				<label style="font-size:11px;color:#64748b">Gorev</label>
				<textarea id="ab-task" placeholder="Ornek: HDOC-00001 icin MSDS dogrulama yap"></textarea>
				<label style="font-size:11px;color:#64748b;margin-top:6px;display:block">Context (JSON, opsiyonel)</label>
				<textarea id="ab-ctx" placeholder='{"document":"HDOC-00001"}'></textarea>
				<button class="btn btn-primary btn-sm" id="ab-run">🚀 Calistir</button>
				<div id="ab-result"></div>
			</div>
		</div>
	`);

	const state = {
		agents: [],
		tools: [],
		selected: null,
	};

	const esc = (s) => frappe.utils.escape_html(String(s == null ? '' : s));

	function renderList() {
		const cat = $('#ab-cat').val();
		const q = ($('#ab-search').val() || '').toLowerCase();
		const $list = $('#ab-list').empty();
		const filtered = state.agents.filter(a => {
			if (cat && a.category !== cat) return false;
			if (q && !(a.agent_name || '').toLowerCase().includes(q)) return false;
			return true;
		});
		if (!filtered.length) { $list.html('<div class="ab-empty">Agent yok</div>'); return; }
		filtered.forEach(a => {
			const $item = $(`
				<div class="ab-item" data-name="${esc(a.name)}">
					<div class="name">${esc(a.agent_name)}</div>
					<div class="meta">
						<span class="badge badge-cat">${esc(a.category || '')}</span>
						<span class="badge ${a.enabled ? 'badge-on' : 'badge-off'}">${a.enabled ? 'aktif' : 'pasif'}</span>
					</div>
				</div>
			`);
			if (state.selected && state.selected.name === a.name) $item.addClass('active');
			$item.on('click', () => loadAgent(a.name));
			$list.append($item);
		});
	}

	function renderDetail() {
		const a = state.selected;
		const $d = $('#ab-detail');
		if (!a) { $d.html('<div class="ab-empty">Soldan bir agent secin</div>'); return; }

		const sp = (a.system_prompt || '').slice(0, 300);
		const selectedTools = new Set(a.tools || []);
		const byCat = {};
		state.tools.forEach(t => {
			(byCat[t.category] = byCat[t.category] || []).push(t);
		});

		let toolsHtml = '';
		Object.keys(byCat).sort().forEach(cat => {
			let chips = '';
			byCat[cat].forEach(t => {
				const on = selectedTools.has(t.name) ? 'on' : '';
				chips += `<label class="ab-chip ${on}" data-tool="${esc(t.name)}" title="${esc(t.description)}">
					<input type="checkbox" ${on ? 'checked' : ''} />
					${esc(t.name)}
				</label>`;
			});
			toolsHtml += `<div class="ab-tool-group"><div class="gtitle">${esc(cat)}</div><div class="ab-chips">${chips}</div></div>`;
		});

		$d.html(`
			<h3>${esc(a.agent_name)}</h3>
			<div class="desc">${esc(a.description || '')}</div>
			<div style="font-size:11px;color:#64748b">Model: <b>${esc(a.model)}</b> · Temp: ${esc(a.temperature)} · Max iter: ${esc(a.max_iterations)}</div>
			<h4>System Prompt</h4>
			<pre>${esc(sp)}${(a.system_prompt || '').length > 300 ? '...' : ''}</pre>
			<h4>Tools</h4>
			${toolsHtml || '<div class="ab-empty">Tool yok</div>'}
			<button class="btn btn-primary btn-sm" id="ab-save-tools" style="margin-top:10px">Tools'u Kaydet</button>
			<button class="btn btn-default btn-sm" id="ab-edit" style="margin-top:10px">Formda Ac</button>
		`);

		$d.find('.ab-chip').on('click', function() {
			$(this).toggleClass('on');
			const cb = $(this).find('input');
			cb.prop('checked', !cb.prop('checked'));
		});
		$d.find('#ab-save-tools').on('click', saveTools);
		$d.find('#ab-edit').on('click', () => frappe.set_route('Form', 'HD AI Agent', a.name));
	}

	function saveTools() {
		const a = state.selected;
		if (!a) return;
		const picked = [];
		$('#ab-detail .ab-chip.on').each(function() {
			picked.push($(this).data('tool'));
		});
		frappe.call({
			method: 'helpdesk.agent_builder.api.save_agent_tools',
			args: { name: a.name, tools: JSON.stringify(picked) },
			callback: (r) => {
				if (r.message && r.message.ok) {
					frappe.show_alert({ message: 'Tools kaydedildi', indicator: 'green' });
					a.tools = picked;
				}
			}
		});
	}

	function loadAgent(name) {
		frappe.call({
			method: 'helpdesk.agent_builder.api.get_agent',
			args: { name },
			callback: (r) => {
				if (r.message) {
					state.selected = r.message;
					renderList();
					renderDetail();
				}
			}
		});
	}

	function runTest() {
		const a = state.selected;
		if (!a) { frappe.msgprint('Once bir agent secin'); return; }
		const task = $('#ab-task').val();
		const ctx = $('#ab-ctx').val();
		if (!task) { frappe.msgprint('Gorev girin'); return; }
		$('#ab-result').html('<div style="padding:10px;color:#64748b">Calisiyor...</div>');
		frappe.call({
			method: 'helpdesk.agent_builder.api.run_agent_api',
			args: { name: a.name, task, context: ctx || null },
			callback: (r) => renderResult(r.message || {}),
			error: (e) => {
				$('#ab-result').html(`<div class="ab-result"><span class="status-err">HATA</span><pre>${esc(JSON.stringify(e, null, 2))}</pre></div>`);
			}
		});
	}

	function renderResult(res) {
		const ok = res.status === 'success';
		const statusCls = ok ? 'status-ok' : 'status-err';
		const statusText = ok ? '✓ BASARILI' : '✗ HATA';
		let traceHtml = '';
		(res.tool_calls || []).forEach((tc, i) => {
			traceHtml += `<details>
				<summary>${i + 1}. ${esc(tc.tool)}</summary>
				<div style="font-size:10px;color:#64748b">args:</div>
				<pre>${esc(JSON.stringify(tc.args || {}, null, 2))}</pre>
				<div style="font-size:10px;color:#64748b">result:</div>
				<pre>${esc(tc.result || '')}</pre>
			</details>`;
		});
		const fa = res.final_answer || '';
		$('#ab-result').html(`
			<div class="ab-result">
				<div><span class="${statusCls}">${statusText}</span> · ${esc(res.iterations || 0)} iter · ${esc(res.duration_ms || 0)} ms</div>
				${res.error ? `<div style="color:#991b1b;margin-top:6px">${esc(res.error)}</div>` : ''}
				${fa ? `<h4 style="margin-top:10px">Yanit</h4><pre>${esc(fa)}</pre>` : ''}
				<div class="ab-trace"><h4>Tool Calls</h4>${traceHtml || '<div style="color:#94a3b8;font-size:11px">Yok</div>'}</div>
			</div>
		`);
	}

	function loadAll() {
		frappe.call({
			method: 'helpdesk.agent_builder.api.list_tools',
			callback: (r) => { state.tools = r.message || []; }
		});
		frappe.call({
			method: 'helpdesk.agent_builder.api.list_agents',
			args: { enabled_only: 0 },
			callback: (r) => { state.agents = r.message || []; renderList(); }
		});
	}

	$('#ab-cat, #ab-search').on('change keyup', renderList);
	$('#ab-run').on('click', runTest);

	loadAll();
};
