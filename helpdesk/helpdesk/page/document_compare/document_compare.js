frappe.pages['document-compare'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Document Comparison',
		single_column: true
	});

	page.set_primary_action('Yeni Karsilastirma', () => openCompareDialog(page), 'add');
	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Tum Karsilastirmalar (HD Document Comparison)', () => frappe.set_route('List', 'HD Document Comparison'));
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(`
		<div id="compare-content" style="padding: 20px;">
			<div class="text-muted text-center" style="padding: 60px;">
				<i class="fa fa-spinner fa-spin fa-3x"></i>
				<p style="margin-top: 16px;">Yukleniyor...</p>
			</div>
		</div>
	`);

	loadComparisons(page);
};

function loadComparisons(page) {
	frappe.call({
		method: 'frappe.client.get_list',
		args: {
			doctype: 'HD Document Comparison',
			fields: ['name', 'title', 'document_a', 'document_b', 'comparison_type',
			         'status', 'similarity_score', 'changes_count', 'creation'],
			limit_page_length: 30,
			order_by: 'creation desc',
		},
		callback: function(r) {
			renderComparisons(page, r.message || []);
		}
	});
}

function renderComparisons(page, comparisons) {
	let html = `
	<style>
		.cmp { max-width: 1200px; }
		.panel { background: white; border-radius: 8px; padding: 20px;
		         border: 1px solid #e2e8f0; margin-bottom: 20px; }
		.panel h3 { font-size: 16px; color: #1e293b; margin: 0 0 16px;
		            padding-bottom: 12px; border-bottom: 1px solid #e2e8f0; font-weight: 600; }
		.cmp-table { width: 100%; border-collapse: collapse; }
		.cmp-table th { background: #f1f5f9; padding: 10px 12px; text-align: left;
		                font-size: 11px; text-transform: uppercase; color: #475569; font-weight: 600; }
		.cmp-table td { padding: 10px 12px; border-bottom: 1px solid #f1f5f9;
		                font-size: 13px; color: #334155; }
		.cmp-table tr:hover td { background: #f8fafc; }
		.badge { display: inline-block; padding: 2px 8px; border-radius: 10px;
		         font-size: 11px; font-weight: 600; }
		.badge-success { background: #dcfce7; color: #166534; }
		.badge-error { background: #fee2e2; color: #991b1b; }
		.badge-warning { background: #fef3c7; color: #92400e; }
		.badge-info { background: #dbeafe; color: #1e40af; }
		.similarity-bar { display: inline-block; width: 120px; height: 14px;
		                  background: #e2e8f0; border-radius: 7px; overflow: hidden; vertical-align: middle; }
		.similarity-fill { height: 100%; background: linear-gradient(90deg, #dc2626, #f59e0b, #16a34a); }
		.empty { text-align: center; padding: 40px; color: #94a3b8; }
	</style>

	<div class="cmp">
		<div class="panel">
			<h3>📊 Karsilastirma Gecmisi</h3>
			${comparisons.length === 0 ? `
				<div class="empty">
					<p>Henuz karsilastirma yapilmamis.</p>
					<button class="btn btn-primary" onclick="window.cmp_new()">Yeni Karsilastirma</button>
				</div>
			` : `
			<table class="cmp-table">
				<thead>
					<tr>
						<th>Baslik</th>
						<th>Dokuman A</th>
						<th>Dokuman B</th>
						<th>Tip</th>
						<th>Benzerlik</th>
						<th>Degisiklik</th>
						<th>Durum</th>
					</tr>
				</thead>
				<tbody>
					${comparisons.map(c => renderCompareRow(c)).join('')}
				</tbody>
			</table>
			`}
		</div>
	</div>
	`;

	$('#compare-content').html(html);
	window.cmp_new = () => openCompareDialog(page);
}

function renderCompareRow(c) {
	const pct = Math.round((c.similarity_score || 0) * 100);
	const sim = c.similarity_score !== null && c.similarity_score !== undefined
		? `<div class="similarity-bar"><div class="similarity-fill" style="width:${pct}%"></div></div> ${pct}%`
		: '-';

	const statusBadge = {
		'Completed': '<span class="badge badge-success">Tamamlandi</span>',
		'Running': '<span class="badge badge-warning">Calisiyor</span>',
		'Error': '<span class="badge badge-error">Hata</span>',
		'Pending': '<span class="badge badge-info">Beklemede</span>',
	}[c.status] || `<span class="badge badge-info">${c.status}</span>`;

	return `
	<tr>
		<td>
			<a href="/app/hd-document-comparison/${c.name}" style="font-weight:600;">${frappe.utils.escape_html(c.title || c.name)}</a>
		</td>
		<td><a href="/app/hd-document/${c.document_a}">${c.document_a}</a></td>
		<td><a href="/app/hd-document/${c.document_b}">${c.document_b}</a></td>
		<td><span class="badge badge-info">${c.comparison_type}</span></td>
		<td>${sim}</td>
		<td>${c.changes_count || 0}</td>
		<td>${statusBadge}</td>
	</tr>
	`;
}

function openCompareDialog(page) {
	const d = new frappe.ui.Dialog({
		title: 'Yeni Karsilastirma',
		fields: [
			{ fieldtype: 'Data', fieldname: 'title', label: 'Baslik' },
			{ fieldtype: 'Link', fieldname: 'document_a', label: 'Dokuman A',
			  options: 'HD Document', reqd: 1,
			  get_query: () => ({ filters: { parsing_status: 'Success' } }) },
			{ fieldtype: 'Link', fieldname: 'document_b', label: 'Dokuman B',
			  options: 'HD Document', reqd: 1,
			  get_query: () => ({ filters: { parsing_status: 'Success' } }) },
			{ fieldtype: 'Select', fieldname: 'comparison_type', label: 'Karsilastirma Tipi',
			  options: 'full\nsemantic\ntext_diff\nstructured', default: 'full', reqd: 1 },
		],
		primary_action_label: 'Karsilastir',
		primary_action: function(values) {
			frappe.call({
				method: 'helpdesk.document_agents.comparator.compare_documents',
				args: values,
				freeze: true,
				freeze_message: 'Karsilastiriliyor (bir dakika surebilir)...',
				callback: function(r) {
					if (r.message && r.message.error) {
						frappe.msgprint({ title: 'Hata', message: r.message.error, indicator: 'red' });
						return;
					}
					d.hide();
					showCompareResult(r.message);
					loadComparisons(page);
				}
			});
		}
	});
	d.show();
}

function showCompareResult(result) {
	const similarity = ((result.similarity_score || 0) * 100).toFixed(1);
	const stats = result.stats || {};
	const semantic = result.semantic || {};

	const html = `
		<div style="padding:20px;">
			<h4 style="margin-bottom:16px;">Benzerlik: ${similarity}%</h4>
			<div style="background:#f1f5f9;padding:16px;border-radius:8px;margin-bottom:16px;">
				<strong>Istatistikler:</strong><br>
				Eklemeler: ${stats.additions || 0}<br>
				Silmeler: ${stats.deletions || 0}<br>
				Degisiklikler: ${stats.changes || 0}<br>
				Toplam: ${stats.total_changes || 0}
			</div>
			${semantic.overall_summary ? `
			<div style="background:#dbeafe;padding:16px;border-radius:8px;margin-bottom:16px;">
				<strong>Semantik Analiz:</strong><br>
				${frappe.utils.escape_html(semantic.overall_summary)}<br><br>
				<strong>Iliski:</strong> ${semantic.document_relationship || '-'}
			</div>
			` : ''}
			<a href="/app/hd-document-comparison/${result.comparison_name}" class="btn btn-primary btn-sm">
				Detayli Goruntule
			</a>
		</div>
	`;

	const d = new frappe.ui.Dialog({
		title: 'Karsilastirma Sonucu',
		size: 'large',
		fields: [{ fieldtype: 'HTML', options: html }],
	});
	d.show();
}
