frappe.pages['doc-workflows'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Document Workflows',
		single_column: true
	});

	page.set_primary_action('Workflow Calistir', () => openRunDialog(page), 'play');
	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Workflow Sablonlari (HD Document Workflow)', () => frappe.set_route('List', 'HD Document Workflow'));
	page.add_menu_item('Workflow Kosulari (HD Document Workflow Run)', () => frappe.set_route('List', 'HD Document Workflow Run'));
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('AI Loglari', () => frappe.set_route('List', 'HD AI Log'));

	$(wrapper).find('.layout-main-section').html(`
		<div id="runner-content" style="padding: 20px;">
			<div class="text-muted text-center" style="padding: 60px;">
				<i class="fa fa-spinner fa-spin fa-3x"></i>
			</div>
		</div>
	`);

	loadRunner(page);
};

function loadRunner(page) {
	Promise.all([
		frappe.db.get_list('HD Document Workflow', {
			fields: ['name', 'workflow_name', 'description', 'enabled', 'trigger_type'],
			filters: { enabled: 1 },
			limit: 20,
		}),
		frappe.db.get_list('HD Document Workflow Run', {
			fields: ['name', 'workflow', 'document', 'status',
			         'current_step', 'total_steps', 'started_at', 'completed_at', 'triggered_by'],
			order_by: 'creation desc',
			limit: 20,
		}),
	]).then(([workflows, runs]) => {
		renderRunner(page, workflows, runs);
	});
}

function renderRunner(page, workflows, runs) {
	let html = `
	<style>
		.runner { max-width: 1200px; }
		.panel { background: white; border-radius: 8px; padding: 20px;
		         border: 1px solid #e2e8f0; margin-bottom: 20px; }
		.panel h3 { font-size: 16px; color: #1e293b; margin: 0 0 16px;
		            padding-bottom: 12px; border-bottom: 1px solid #e2e8f0; font-weight: 600; }
		.wf-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
		.wf-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px;
		           padding: 16px; cursor: pointer; transition: all 0.2s; }
		.wf-card:hover { background: #dbeafe; border-color: #3b82f6; transform: translateY(-2px); }
		.wf-title { font-weight: 600; font-size: 14px; color: #1e293b; margin-bottom: 6px; }
		.wf-desc { font-size: 12px; color: #64748b; min-height: 30px; }
		.wf-trigger { display: inline-block; padding: 2px 8px; background: #dbeafe;
		              color: #1e40af; border-radius: 10px; font-size: 11px; margin-top: 8px; }
		.runs-table { width: 100%; border-collapse: collapse; }
		.runs-table th { background: #f1f5f9; padding: 10px 12px; text-align: left;
		                 font-size: 11px; text-transform: uppercase; color: #475569; font-weight: 600; }
		.runs-table td { padding: 10px 12px; border-bottom: 1px solid #f1f5f9;
		                 font-size: 13px; color: #334155; }
		.badge { display: inline-block; padding: 2px 8px; border-radius: 10px;
		         font-size: 11px; font-weight: 600; }
		.badge-success { background: #dcfce7; color: #166534; }
		.badge-error { background: #fee2e2; color: #991b1b; }
		.badge-warning { background: #fef3c7; color: #92400e; }
		.badge-info { background: #dbeafe; color: #1e40af; }
		.badge-secondary { background: #f1f5f9; color: #475569; }
		.progress-bar { background: #e2e8f0; border-radius: 4px; height: 8px; overflow: hidden;
		                display: inline-block; width: 100px; vertical-align: middle; }
		.progress-fill { background: linear-gradient(90deg, #3b82f6, #8b5cf6); height: 100%; }
		.empty { text-align: center; padding: 40px; color: #94a3b8; }
	</style>

	<div class="runner">
		<div class="panel">
			<h3>⚡ Mevcut Workflow'lar</h3>
			${workflows.length === 0 ? `
				<div class="empty">
					<p>Henuz workflow yok.</p>
					<a href="/app/hd-document-workflow/new" class="btn btn-primary btn-sm">Yeni Workflow Olustur</a>
				</div>
			` : `
			<div class="wf-grid">
				${workflows.map(w => `
					<div class="wf-card" onclick="window.runner_run('${w.name}')">
						<div class="wf-title">${frappe.utils.escape_html(w.workflow_name || w.name)}</div>
						<div class="wf-desc">${frappe.utils.escape_html(w.description || '(Aciklama yok)')}</div>
						<div class="wf-trigger">${w.trigger_type}</div>
					</div>
				`).join('')}
			</div>
			`}
		</div>

		<div class="panel">
			<h3>📋 Son Calistirmalar</h3>
			${runs.length === 0 ? `
				<div class="empty">Henuz calistirma yok.</div>
			` : `
			<table class="runs-table">
				<thead>
					<tr>
						<th>Run ID</th>
						<th>Workflow</th>
						<th>Dokuman</th>
						<th>Durum</th>
						<th>Ilerleme</th>
						<th>Kullanici</th>
						<th>Baslangic</th>
					</tr>
				</thead>
				<tbody>
					${runs.map(r => renderRunRow(r)).join('')}
				</tbody>
			</table>
			`}
		</div>
	</div>
	`;

	$('#runner-content').html(html);

	window.runner_run = (workflowName) => runWorkflow(page, workflowName);
}

function renderRunRow(r) {
	const statusBadge = {
		'Completed': '<span class="badge badge-success">Tamamlandi</span>',
		'Running': '<span class="badge badge-warning">Calisiyor</span>',
		'Error': '<span class="badge badge-error">Hata</span>',
		'Queued': '<span class="badge badge-info">Kuyrukta</span>',
		'Cancelled': '<span class="badge badge-secondary">Iptal</span>',
	}[r.status] || `<span class="badge badge-secondary">${r.status}</span>`;

	const progressPct = r.total_steps > 0 ? (r.current_step / r.total_steps * 100) : 0;
	const progress = `<div class="progress-bar"><div class="progress-fill" style="width:${progressPct}%"></div></div> ${r.current_step || 0}/${r.total_steps || 0}`;

	return `
	<tr>
		<td><a href="/app/hd-document-workflow-run/${r.name}" style="font-weight:600;">${r.name}</a></td>
		<td>${frappe.utils.escape_html(r.workflow || '-')}</td>
		<td><a href="/app/hd-document/${r.document}">${r.document}</a></td>
		<td>${statusBadge}</td>
		<td>${progress}</td>
		<td>${frappe.utils.escape_html(r.triggered_by || '-')}</td>
		<td>${r.started_at ? frappe.datetime.str_to_user(r.started_at) : '-'}</td>
	</tr>
	`;
}

function openRunDialog(page) {
	const d = new frappe.ui.Dialog({
		title: 'Workflow Calistir',
		fields: [
			{ fieldtype: 'Link', fieldname: 'workflow', label: 'Workflow',
			  options: 'HD Document Workflow', reqd: 1,
			  get_query: () => ({ filters: { enabled: 1 } }) },
			{ fieldtype: 'Link', fieldname: 'document', label: 'Dokuman',
			  options: 'HD Document', reqd: 1,
			  get_query: () => ({ filters: { parsing_status: 'Success' } }) },
			{ fieldtype: 'Check', fieldname: 'sync', label: 'Senkron Calistir',
			  default: 0 },
		],
		primary_action_label: 'Baslat',
		primary_action: function(values) {
			frappe.call({
				method: 'helpdesk.document_agents.workflow_engine.run_workflow',
				args: {
					workflow_name: values.workflow,
					document_name: values.document,
					sync: values.sync ? 1 : 0,
				},
				freeze: values.sync ? true : false,
				freeze_message: 'Workflow calisiyor...',
				callback: function(r) {
					if (r.message && r.message.error) {
						frappe.msgprint({ title: 'Hata', message: r.message.error, indicator: 'red' });
						return;
					}
					d.hide();
					frappe.show_alert({
						message: `Workflow baslatildi: ${r.message.run_name}`,
						indicator: 'green'
					});
					loadRunner(page);
				}
			});
		}
	});
	d.show();
}

function runWorkflow(page, workflowName) {
	const d = new frappe.ui.Dialog({
		title: `Workflow Calistir: ${workflowName}`,
		fields: [
			{ fieldtype: 'Link', fieldname: 'document', label: 'Dokuman',
			  options: 'HD Document', reqd: 1,
			  get_query: () => ({ filters: { parsing_status: 'Success' } }) },
			{ fieldtype: 'Check', fieldname: 'sync', label: 'Senkron Calistir', default: 0 },
		],
		primary_action_label: 'Baslat',
		primary_action: function(values) {
			frappe.call({
				method: 'helpdesk.document_agents.workflow_engine.run_workflow',
				args: {
					workflow_name: workflowName,
					document_name: values.document,
					sync: values.sync ? 1 : 0,
				},
				freeze: values.sync ? true : false,
				freeze_message: 'Workflow calisiyor...',
				callback: function(r) {
					if (r.message && r.message.error) {
						frappe.msgprint({ title: 'Hata', message: r.message.error, indicator: 'red' });
						return;
					}
					d.hide();
					frappe.show_alert({
						message: `Run olusturuldu: ${r.message.run_name}`,
						indicator: 'green'
					});
					setTimeout(() => loadRunner(page), 1000);
				}
			});
		}
	});
	d.show();
}
