frappe.pages['document-workspace'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Document Workspace',
		single_column: true
	});

	page.set_primary_action('Belge Yukle', () => openUploadDialog(page), 'add');

	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('Tum Belgeler (HD Document)', () => frappe.set_route('List', 'HD Document'));
	page.add_menu_item('Workflow Sablonlari', () => frappe.set_route('List', 'HD Document Workflow'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(`
		<div id="docws-content" style="padding: 20px;">
			<div class="text-muted text-center" style="padding: 60px;">
				<i class="fa fa-spinner fa-spin fa-3x"></i>
				<p style="margin-top: 16px;">Yukleniyor...</p>
			</div>
		</div>
	`);

	loadWorkspace(page);
};

function loadWorkspace(page) {
	frappe.call({
		method: 'frappe.client.get_list',
		args: {
			doctype: 'HD Document',
			fields: ['name', 'document_name', 'category', 'status', 'parsing_status',
			         'file_type', 'file_size', 'page_count', 'creation'],
			limit_page_length: 50,
			order_by: 'creation desc',
		},
		callback: function(r) {
			renderWorkspace(page, r.message || []);
		}
	});
}

function renderWorkspace(page, documents) {
	const counts = {
		total: documents.length,
		parsed: documents.filter(d => d.parsing_status === 'Success').length,
		pending: documents.filter(d => d.parsing_status === 'Pending' || d.parsing_status === 'Running').length,
		error: documents.filter(d => d.parsing_status === 'Error').length,
	};

	let html = `
	<style>
		.docws { max-width: 1200px; }
		.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
		             gap: 16px; margin-bottom: 24px; }
		.stat-card { background: white; border-radius: 8px; padding: 18px;
		             border: 1px solid #e2e8f0; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
		.stat-label { font-size: 11px; text-transform: uppercase; color: #64748b;
		              letter-spacing: 0.5px; margin-bottom: 8px; font-weight: 600; }
		.stat-value { font-size: 32px; font-weight: 700; color: #1e293b; }
		.stat-value.primary { color: #3b82f6; }
		.stat-value.success { color: #16a34a; }
		.stat-value.warning { color: #f59e0b; }
		.stat-value.danger { color: #dc2626; }
		.panel { background: white; border-radius: 8px; padding: 20px;
		         border: 1px solid #e2e8f0; margin-bottom: 20px; }
		.panel h3 { font-size: 16px; color: #1e293b; margin: 0 0 16px;
		            padding-bottom: 12px; border-bottom: 1px solid #e2e8f0; font-weight: 600; }
		.doc-table { width: 100%; border-collapse: collapse; }
		.doc-table th { background: #f1f5f9; padding: 10px 12px; text-align: left;
		                font-size: 11px; text-transform: uppercase; color: #475569; font-weight: 600; }
		.doc-table td { padding: 10px 12px; border-bottom: 1px solid #f1f5f9;
		                font-size: 13px; color: #334155; }
		.doc-table tr:hover td { background: #f8fafc; cursor: pointer; }
		.badge { display: inline-block; padding: 2px 8px; border-radius: 10px;
		         font-size: 11px; font-weight: 600; }
		.badge-success { background: #dcfce7; color: #166534; }
		.badge-error { background: #fee2e2; color: #991b1b; }
		.badge-warning { background: #fef3c7; color: #92400e; }
		.badge-info { background: #dbeafe; color: #1e40af; }
		.badge-secondary { background: #f1f5f9; color: #475569; }
		.action-btns button { margin-right: 4px; font-size: 11px !important; padding: 2px 8px !important; }
		.empty { text-align: center; padding: 40px; color: #94a3b8; }
	</style>

	<div class="docws">
		<div class="stat-grid">
			<div class="stat-card">
				<div class="stat-label">Toplam Belge</div>
				<div class="stat-value primary">${counts.total}</div>
			</div>
			<div class="stat-card">
				<div class="stat-label">Parse Edilmis</div>
				<div class="stat-value success">${counts.parsed}</div>
			</div>
			<div class="stat-card">
				<div class="stat-label">Beklemede</div>
				<div class="stat-value warning">${counts.pending}</div>
			</div>
			<div class="stat-card">
				<div class="stat-label">Hata</div>
				<div class="stat-value danger">${counts.error}</div>
			</div>
		</div>

		<div class="panel">
			<h3>📄 Son Belgeler</h3>
			${documents.length === 0 ? `
				<div class="empty">
					<p>Henuz belge yok. "Belge Yukle" butonuna tiklayarak basla.</p>
				</div>
			` : `
			<table class="doc-table">
				<thead>
					<tr>
						<th>Ad</th>
						<th>Kategori</th>
						<th>Tip</th>
						<th>Sayfa</th>
						<th>Parse</th>
						<th>Durum</th>
						<th>Islemler</th>
					</tr>
				</thead>
				<tbody>
					${documents.map(d => renderDocRow(d)).join('')}
				</tbody>
			</table>
			`}
		</div>
	</div>
	`;

	$('#docws-content').html(html);

	bindActions();
}

function renderDocRow(d) {
	const statusBadge = getStatusBadge(d.parsing_status);
	const docStatusBadge = getDocStatusBadge(d.status);
	const fileType = (d.file_type || '?').toUpperCase();

	return `
	<tr data-doc="${d.name}">
		<td>
			<a href="/app/hd-document/${d.name}" style="font-weight:600;">${frappe.utils.escape_html(d.document_name || d.name)}</a>
			<div style="font-size:11px;color:#94a3b8;">${d.name}</div>
		</td>
		<td>${d.category ? `<span class="badge badge-info">${frappe.utils.escape_html(d.category)}</span>` : '-'}</td>
		<td><span class="badge badge-secondary">${fileType}</span></td>
		<td>${d.page_count || '-'}</td>
		<td>${statusBadge}</td>
		<td>${docStatusBadge}</td>
		<td class="action-btns">
			<button class="btn btn-xs btn-default" title="Siniflandir" onclick="window.docws_action('${d.name}', 'classify')">🏷️</button>
			<button class="btn btn-xs btn-default" title="Ozet Cikar" onclick="window.docws_action('${d.name}', 'summarize')">📝</button>
			<button class="btn btn-xs btn-default" title="Varlik Cikar" onclick="window.docws_action('${d.name}', 'entities')">🔍</button>
			<button class="btn btn-xs btn-default" title="Dogrula" onclick="window.docws_action('${d.name}', 'verify')">✅</button>
			<button class="btn btn-xs btn-default" title="Soru Sor" onclick="window.docws_action('${d.name}', 'query')">💬</button>
			<button class="btn btn-xs btn-primary" title="AI Agent" onclick="window.docws_action('${d.name}', 'agent')">🤖</button>
		</td>
	</tr>
	`;
}

function getStatusBadge(status) {
	if (status === 'Success') return '<span class="badge badge-success">Parse OK</span>';
	if (status === 'Error') return '<span class="badge badge-error">Hata</span>';
	if (status === 'Running') return '<span class="badge badge-warning">Islenityor</span>';
	return '<span class="badge badge-secondary">Beklemede</span>';
}

function getDocStatusBadge(status) {
	const map = {
		'Pending': 'badge-secondary',
		'Uploaded': 'badge-info',
		'Parsing': 'badge-warning',
		'Parsed': 'badge-success',
		'Analyzed': 'badge-success',
		'Error': 'badge-error',
	};
	return `<span class="badge ${map[status] || 'badge-secondary'}">${status || '-'}</span>`;
}

function bindActions() {
	window.docws_action = function(docName, action) {
		const actionMap = {
			classify: { method: 'helpdesk.document_agents.analysis_tools.classify_document', label: 'Siniflandirma' },
			summarize: { method: 'helpdesk.document_agents.analysis_tools.summarize_document', label: 'Ozet' },
			entities: { method: 'helpdesk.document_agents.analysis_tools.extract_entities', label: 'Varlik Cikarma' },
			verify: { method: 'helpdesk.document_agents.analysis_tools.verify_document', label: 'Dogrulama' },
			query: { method: 'helpdesk.document_agents.analysis_tools.custom_llm_query', label: 'Soru-Cevap' },
			agent: { method: 'helpdesk.document_agents.react_agent.run_document_agent', label: 'AI Agent' },
		};

		const act = actionMap[action];
		if (!act) return;

		if (action === 'query') {
			frappe.prompt(
				[{ fieldname: 'question', fieldtype: 'Small Text', label: 'Soru', reqd: 1 }],
				function(values) {
					runAction(docName, act.method, { document: docName, question: values.question }, act.label);
				},
				'Belgeye Soru Sor',
				'Sor'
			);
		} else if (action === 'agent') {
			frappe.prompt(
				[{ fieldname: 'task', fieldtype: 'Small Text', label: 'Gorev',
				   reqd: 1,
				   description: 'AI agent bu gorevi yerine getirmek icin uygun tool\'lari kendi secer.',
				   default: 'Bu belgeyi analiz et ve ana noktalarini ozetle' }],
				function(values) {
					runAction(docName, act.method, { document: docName, task: values.task }, act.label);
				},
				'AI Agent Calistir',
				'Baslat'
			);
		} else {
			runAction(docName, act.method, { document: docName }, act.label);
		}
	};
}

function runAction(docName, method, args, label) {
	frappe.show_alert({ message: `${label} baslatiliyor: ${docName}`, indicator: 'blue' });

	frappe.call({
		method: method,
		args: args,
		freeze: true,
		freeze_message: `${label} isleniyor...`,
		callback: function(r) {
			if (r.message && r.message.error) {
				frappe.msgprint({
					title: 'Hata',
					message: r.message.error,
					indicator: 'red',
				});
				return;
			}

			frappe.show_alert({ message: `${label} tamamlandi`, indicator: 'green' });

			const d = new frappe.ui.Dialog({
				title: `${label}: ${docName}`,
				size: 'large',
				fields: [
					{
						fieldtype: 'HTML',
						fieldname: 'result',
						options: `<pre style="background:#f1f5f9;padding:12px;border-radius:6px;font-size:11px;max-height:500px;overflow:auto;">${frappe.utils.escape_html(JSON.stringify(r.message, null, 2))}</pre>`,
					},
				],
				primary_action_label: 'Kapat',
				primary_action: function() { d.hide(); },
			});
			d.show();
		},
		error: function(r) {
			frappe.msgprint({
				title: 'Hata',
				message: (r && r.message) || 'Bilinmeyen hata',
				indicator: 'red',
			});
		}
	});
}

function openUploadDialog(page) {
	const d = new frappe.ui.Dialog({
		title: 'Belge Yukle',
		fields: [
			{ fieldtype: 'Data', fieldname: 'document_name', label: 'Belge Adi', reqd: 1 },
			{ fieldtype: 'Select', fieldname: 'category', label: 'Kategori',
			  options: '\nContract\nReport\nCertificate\nComplaint\nInvoice\nMSDS\nSOP\nTechnicalSpec\nRegulation\nQualityReport\nOther' },
			{ fieldtype: 'Attach', fieldname: 'file', label: 'Dosya', reqd: 1 },
			{ fieldtype: 'Select', fieldname: 'language', label: 'Dil',
			  options: 'tr\nen\nde\nfr', default: 'tr' },
			{ fieldtype: 'Check', fieldname: 'parse_now', label: 'Hemen Parse Et', default: 1 },
		],
		primary_action_label: 'Yukle ve Olustur',
		primary_action: function(values) {
			frappe.call({
				method: 'helpdesk.document_agents.document_processor.create_document',
				args: {
					document_name: values.document_name,
					file_url: values.file,
					category: values.category,
					language: values.language,
					parse_now: values.parse_now ? 1 : 0,
				},
				freeze: true,
				freeze_message: 'Belge olusturuluyor ve parse ediliyor (bu islem bir dakika surebilir)...',
				callback: function(r) {
					if (r.message && r.message.error) {
						frappe.msgprint({ title: 'Hata', message: r.message.error, indicator: 'red' });
					} else {
						frappe.show_alert({ message: 'Belge olusturuldu: ' + r.message.name, indicator: 'green' });
						d.hide();
						loadWorkspace(page);
					}
				}
			});
		}
	});
	d.show();
}
