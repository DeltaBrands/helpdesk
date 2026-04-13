frappe.pages['ai-knowledge-base'].on_page_load = function(wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'AI Knowledge Base (RAG)',
		single_column: true
	});

	page.set_primary_action('Yeni KB', () => openCreateKbDialog(), 'add');

	// Standard AI Hub navigation
	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('🤖 AI Ticket Assist', () => window.location.href = '/app/ai-ticket-assist');
	page.add_menu_item('📝 Prompt Library', () => window.location.href = '/app/ai-prompt-library');
	page.add_menu_item('🛠️ Agent Builder', () => window.location.href = '/app/ai-agent-builder');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(shell());
	bindTabs();
	loadKbs();
};

function esc(s) {
	return frappe.utils.escape_html(String(s == null ? '' : s));
}

function shell() {
	return `
	<style>
		.kb-root { max-width: 1200px; padding: 20px; }
		.kb-card { background:#fff; border:1px solid #e2e8f0; border-radius:8px; padding:20px; margin-bottom:20px;
		           box-shadow:0 1px 3px rgba(0,0,0,0.05); }
		.kb-card h3 { font-size:16px; color:#1e293b; margin:0 0 16px; padding-bottom:12px;
		              border-bottom:1px solid #e2e8f0; font-weight:600; }
		.kb-head { display:flex; gap:16px; align-items:center; flex-wrap:wrap; }
		.kb-stat { font-size:12px; color:#64748b; }
		.kb-stat b { color:#1e293b; font-size:14px; }
		.kb-tabs { display:flex; gap:8px; border-bottom:1px solid #e2e8f0; margin-bottom:16px; }
		.kb-tab { padding:10px 16px; cursor:pointer; font-size:13px; color:#64748b;
		          border-bottom:2px solid transparent; font-weight:500; }
		.kb-tab.active { color:#3b82f6; border-bottom-color:#3b82f6; font-weight:600; }
		.kb-panel { display:none; }
		.kb-panel.active { display:block; }
		.kb-field { margin-bottom:12px; }
		.kb-field label { display:block; font-size:12px; color:#475569; font-weight:600; margin-bottom:4px; }
		.kb-field input, .kb-field select, .kb-field textarea {
			width:100%; border:1px solid #e2e8f0; border-radius:6px; padding:8px 10px; font-size:13px;
		}
		.kb-field textarea { min-height:100px; font-family:inherit; }
		.kb-result { background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px;
		             padding:12px; margin-top:12px; font-size:12px; }
		.kb-hit { border:1px solid #e2e8f0; border-radius:6px; padding:12px; margin-bottom:10px; background:#fff; }
		.kb-hit .score-bar { height:4px; background:#e2e8f0; border-radius:2px; overflow:hidden; margin:6px 0; }
		.kb-hit .score-fill { height:100%; background:linear-gradient(90deg,#3b82f6,#8b5cf6); }
		.kb-hit .snippet { font-size:12px; color:#334155; line-height:1.5; }
		.kb-hit .meta { font-size:11px; color:#64748b; margin-top:6px; }
		.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:11px; font-weight:600; }
		.badge-info { background:#dbeafe; color:#1e40af; }
		.badge-success { background:#dcfce7; color:#166534; }
		.badge-error { background:#fee2e2; color:#991b1b; }
		.kb-citation { font-size:11px; background:#f1f5f9; padding:4px 8px; border-radius:4px; margin:3px; display:inline-block; }
		.kb-answer { background:#f0f9ff; border:1px solid #bae6fd; border-radius:6px; padding:14px;
		             font-size:14px; color:#0c4a6e; line-height:1.6; white-space:pre-wrap; }
	</style>
	<div class="kb-root">
		<div class="kb-card">
			<div class="kb-head">
				<div style="flex:1;min-width:220px;">
					<label style="font-size:12px;color:#475569;font-weight:600;">Knowledge Base</label>
					<select id="kb-select" class="form-control" style="max-width:360px;"></select>
				</div>
				<div class="kb-stat">Chunk: <b id="kb-chunk-count">0</b></div>
				<div class="kb-stat">Son indeks: <b id="kb-last-indexed">-</b></div>
				<button class="btn btn-default btn-sm" id="kb-refresh">Yenile</button>
				<button class="btn btn-danger btn-sm" id="kb-delete">Sil</button>
			</div>
		</div>

		<div class="kb-card">
			<div class="kb-tabs">
				<div class="kb-tab active" data-tab="ingest">📥 Ingest</div>
				<div class="kb-tab" data-tab="search">🔍 Search</div>
				<div class="kb-tab" data-tab="qa">💬 QA</div>
			</div>

			<div class="kb-panel active" data-panel="ingest">
				<div class="kb-field">
					<label>Kaynak Tipi</label>
					<select id="ing-source-type">
						<option value="document">document (HD Document)</option>
						<option value="ticket">ticket (HD Ticket)</option>
						<option value="manual">manual (serbest metin)</option>
					</select>
				</div>
				<div class="kb-field" id="ing-source-id-wrap">
					<label>Kaynak ID</label>
					<input id="ing-source-id" type="text" placeholder="HDOC-... veya HDT-...">
				</div>
				<div class="kb-field" id="ing-text-wrap" style="display:none;">
					<label>Serbest Metin</label>
					<textarea id="ing-text" placeholder="Chunk'lanacak metni buraya yapistirin..."></textarea>
				</div>
				<button class="btn btn-primary btn-sm" id="ing-run">Ingest Et</button>
				<div id="ing-result"></div>
			</div>

			<div class="kb-panel" data-panel="search">
				<div class="kb-field">
					<label>Sorgu</label>
					<input id="srch-query" type="text" placeholder="Aranacak sorgu...">
				</div>
				<div class="kb-field">
					<label>Top K: <span id="srch-topk-val">5</span></label>
					<input id="srch-topk" type="range" min="1" max="20" value="5">
				</div>
				<button class="btn btn-primary btn-sm" id="srch-run">Ara</button>
				<div id="srch-result" style="margin-top:16px;"></div>
			</div>

			<div class="kb-panel" data-panel="qa">
				<div class="kb-field">
					<label>Soru</label>
					<textarea id="qa-question" placeholder="Bilgi tabanina soru sor..."></textarea>
				</div>
				<button class="btn btn-primary btn-sm" id="qa-run">Sor</button>
				<div id="qa-result" style="margin-top:16px;"></div>
			</div>
		</div>
	</div>
	`;
}

function bindTabs() {
	$(document).off('click.kbtabs').on('click.kbtabs', '.kb-tab', function() {
		const tab = $(this).data('tab');
		$('.kb-tab').removeClass('active');
		$(this).addClass('active');
		$('.kb-panel').removeClass('active');
		$(`.kb-panel[data-panel="${tab}"]`).addClass('active');
	});
	$(document).off('change.kbsrc').on('change.kbsrc', '#ing-source-type', function() {
		const v = $(this).val();
		if (v === 'manual') {
			$('#ing-source-id-wrap').hide();
			$('#ing-text-wrap').show();
		} else {
			$('#ing-source-id-wrap').show();
			$('#ing-text-wrap').hide();
		}
	});
	$(document).off('input.kbtopk').on('input.kbtopk', '#srch-topk', function() {
		$('#srch-topk-val').text($(this).val());
	});
	$(document).off('click.kbrefresh').on('click.kbrefresh', '#kb-refresh', loadKbs);
	$(document).off('click.kbdelete').on('click.kbdelete', '#kb-delete', deleteKb);
	$(document).off('change.kbsel').on('change.kbsel', '#kb-select', updateKbStats);
	$(document).off('click.kbing').on('click.kbing', '#ing-run', runIngest);
	$(document).off('click.kbsrch').on('click.kbsrch', '#srch-run', runSearch);
	$(document).off('click.kbqa').on('click.kbqa', '#qa-run', runQA);
}

function openCreateKbDialog() {
	const d = new frappe.ui.Dialog({
		title: 'Yeni Knowledge Base',
		fields: [
			{fieldname:'kb_name', fieldtype:'Data', label:'KB Adi', reqd:1},
			{fieldname:'description', fieldtype:'Small Text', label:'Aciklama'}
		],
		primary_action_label: 'Olustur',
		primary_action(values) {
			frappe.call({
				method: 'helpdesk.rag.api.create_kb',
				args: values,
				callback: (r) => {
					if (r.message) {
						frappe.show_alert({message:'KB olusturuldu', indicator:'green'});
						d.hide();
						loadKbs();
					}
				}
			});
		}
	});
	d.show();
}

let KBS = [];

function loadKbs() {
	frappe.call({
		method: 'helpdesk.rag.api.list_kbs',
		callback: (r) => {
			KBS = r.message || [];
			const $sel = $('#kb-select').empty();
			if (!KBS.length) {
				$sel.append('<option value="">-- KB yok --</option>');
				updateKbStats();
				return;
			}
			KBS.forEach(k => {
				$sel.append(`<option value="${esc(k.name)}">${esc(k.kb_name)}</option>`);
			});
			updateKbStats();
		}
	});
}

function currentKb() {
	const name = $('#kb-select').val();
	return KBS.find(k => k.name === name);
}

function updateKbStats() {
	const kb = currentKb();
	$('#kb-chunk-count').text(kb ? (kb.chunk_count || 0) : 0);
	$('#kb-last-indexed').text(kb && kb.last_indexed ? esc(kb.last_indexed) : '-');
}

function deleteKb() {
	const kb = currentKb();
	if (!kb) return;
	frappe.confirm(`"${esc(kb.kb_name)}" KB'sindeki TUM chunk'lar silinsin mi?`, () => {
		frappe.call({
			method: 'helpdesk.rag.api.delete_kb_api',
			args: {kb_name: kb.name},
			callback: (r) => {
				frappe.show_alert({message:`${(r.message||{}).removed||0} chunk silindi`, indicator:'orange'});
				loadKbs();
			}
		});
	});
}

function runIngest() {
	const kb = currentKb();
	if (!kb) { frappe.msgprint('Once KB secin'); return; }
	const st = $('#ing-source-type').val();
	const $res = $('#ing-result');
	$res.html('<div class="kb-result">Ingest ediliyor...</div>');

	let method, args;
	if (st === 'document') {
		method = 'helpdesk.rag.api.ingest_document_api';
		args = {kb_name: kb.name, document_name: $('#ing-source-id').val()};
	} else if (st === 'ticket') {
		method = 'helpdesk.rag.api.ingest_ticket_api';
		args = {kb_name: kb.name, ticket_name: $('#ing-source-id').val()};
	} else {
		method = 'helpdesk.rag.api.ingest_text_api';
		args = {kb_name: kb.name, text: $('#ing-text').val(), source_type: 'manual', source_id: 'manual-' + Date.now()};
	}

	frappe.call({
		method, args,
		callback: (r) => {
			const m = r.message || {};
			const ok = m.status === 'ok';
			const badge = ok ? 'badge-success' : 'badge-error';
			$res.html(`
				<div class="kb-result">
					<span class="badge ${badge}">${esc(m.status)}</span>
					Eklenen: <b>${esc(m.chunks_added || 0)}</b> chunk ·
					Sure: <b>${esc(m.duration_ms || 0)}ms</b>
					${m.error ? `<div style="color:#991b1b;margin-top:6px;">${esc(m.error)}</div>` : ''}
				</div>
			`);
			if (ok) loadKbs();
		}
	});
}

function runSearch() {
	const kb = currentKb();
	if (!kb) { frappe.msgprint('Once KB secin'); return; }
	const q = $('#srch-query').val();
	if (!q) { frappe.msgprint('Sorgu girin'); return; }
	const $res = $('#srch-result');
	$res.html('<div class="kb-result">Araniyor...</div>');

	frappe.call({
		method: 'helpdesk.rag.api.search_kb',
		args: {kb_name: kb.name, query: q, top_k: parseInt($('#srch-topk').val())},
		callback: (r) => {
			const hits = r.message || [];
			if (!hits.length) { $res.html('<div class="kb-result">Sonuc yok</div>'); return; }
			$res.html(hits.map(h => {
				const pct = Math.max(0, Math.min(100, Math.round((h.score || 0) * 100)));
				return `
				<div class="kb-hit">
					<div style="display:flex;justify-content:space-between;">
						<span class="badge badge-info">${esc(h.source_type)}/${esc(h.source_id)}</span>
						<span style="font-size:11px;color:#64748b;">score: ${esc((h.score||0).toFixed(4))}</span>
					</div>
					<div class="score-bar"><div class="score-fill" style="width:${pct}%"></div></div>
					<div class="snippet">${esc(h.snippet || h.content || '')}</div>
					<div class="meta">chunk_id: ${esc(h.chunk_id)}</div>
				</div>`;
			}).join(''));
		}
	});
}

function runQA() {
	const kb = currentKb();
	if (!kb) { frappe.msgprint('Once KB secin'); return; }
	const q = $('#qa-question').val();
	if (!q) { frappe.msgprint('Soru girin'); return; }
	const $res = $('#qa-result');
	$res.html('<div class="kb-result">Dusunuluyor...</div>');

	frappe.call({
		method: 'helpdesk.rag.api.ask_kb',
		args: {kb_name: kb.name, question: q, top_k: 5},
		callback: (r) => {
			const m = r.message || {};
			if (m.error) { $res.html(`<div class="kb-result" style="color:#991b1b;">${esc(m.error)}</div>`); return; }
			const citesHtml = (m.citations || []).map(c =>
				`<span class="kb-citation">${esc(c.source_type)}/${esc(c.source_id)} (${esc((c.score||0).toFixed(3))})</span>`
			).join('');
			$res.html(`
				<div class="kb-answer">${esc(m.answer || 'Cevap yok')}</div>
				<div style="margin-top:12px;font-size:11px;color:#64748b;">Sure: ${esc(m.duration_ms || 0)}ms</div>
				<div style="margin-top:8px;">${citesHtml}</div>
			`);
		}
	});
}
