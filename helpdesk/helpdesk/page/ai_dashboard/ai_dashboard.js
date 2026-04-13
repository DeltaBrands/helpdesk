frappe.pages['ai-dashboard'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'AI Dashboard',
		single_column: true
	});

	page.set_primary_action('Yenile', () => loadDashboard(page), 'refresh');

	// AI Hub navigation - consistent across all AI pages
	page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	page.add_menu_item('📄 Belge Workspace', () => window.location.href = '/app/document-workspace');
	page.add_menu_item('🔀 Belge Karsilastirma', () => window.location.href = '/app/document-compare');
	page.add_menu_item('⚙️ Workflow Runner', () => window.location.href = '/app/doc-workflows');
	page.add_menu_item('---', () => {});
	page.add_menu_item('Ayarlar (HD AI Settings)', () => frappe.set_route('Form', 'HD AI Settings'));
	page.add_menu_item('Tum Loglar (HD AI Log)', () => frappe.set_route('List', 'HD AI Log'));
	page.add_menu_item('Workflow Sablonlari', () => frappe.set_route('List', 'HD Document Workflow'));
	page.add_menu_item('Belgeler (HD Document)', () => frappe.set_route('List', 'HD Document'));
	page.add_menu_item('---', () => {});
	page.add_menu_item('Helpdesk Ana Sayfa', () => window.location.href = '/helpdesk');

	$(wrapper).find('.layout-main-section').html(`
		<div id="ai-dashboard-content" style="padding: 20px;">
			<div class="text-muted text-center" style="padding: 60px;">
				<i class="fa fa-spinner fa-spin fa-3x"></i>
				<p style="margin-top: 16px;">AI Dashboard yukleniyor...</p>
			</div>
		</div>
	`);

	loadDashboard(page);
};

function loadDashboard(page) {
	frappe.call({
		method: 'helpdesk.llm_logger.get_dashboard_stats',
		callback: function(r) {
			if (r.message) {
				renderDashboard(r.message);
			}
		}
	});
}

function renderDashboard(stats) {
	const s = stats.settings || {};
	const counts = stats.counts || {};
	const ops = stats.by_operation || [];
	const errors = stats.recent_errors || [];

	const successColor = stats.success_rate >= 90 ? '#16a34a' :
	                     stats.success_rate >= 70 ? '#f59e0b' : '#dc2626';

	const budgetPct = s.budget > 0 ? (s.this_month_cost / s.budget * 100) : 0;

	let html = `
	<style>
		.ai-dash { max-width: 1200px; }
		.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 24px; }
		.stat-card { background: white; border-radius: 8px; padding: 18px; border: 1px solid #e2e8f0;
		             box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
		.stat-label { font-size: 11px; text-transform: uppercase; color: #64748b;
		              letter-spacing: 0.5px; margin-bottom: 8px; font-weight: 600; }
		.stat-value { font-size: 28px; font-weight: 700; color: #1e293b; line-height: 1; }
		.stat-suffix { font-size: 13px; color: #64748b; font-weight: 400; margin-left: 4px; }
		.stat-card.primary .stat-value { color: #3b82f6; }
		.stat-card.success .stat-value { color: #16a34a; }
		.stat-card.warning .stat-value { color: #f59e0b; }
		.stat-card.danger .stat-value { color: #dc2626; }
		.panel { background: white; border-radius: 8px; padding: 20px; border: 1px solid #e2e8f0;
		         margin-bottom: 20px; }
		.panel h3 { font-size: 16px; color: #1e293b; margin: 0 0 16px;
		            padding-bottom: 12px; border-bottom: 1px solid #e2e8f0; font-weight: 600; }
		.ai-table { width: 100%; border-collapse: collapse; }
		.ai-table th { background: #f1f5f9; padding: 10px 12px; text-align: left;
		               font-size: 11px; text-transform: uppercase; color: #475569; font-weight: 600; }
		.ai-table td { padding: 10px 12px; border-bottom: 1px solid #f1f5f9;
		               font-size: 13px; color: #334155; }
		.ai-table tr:hover td { background: #f8fafc; }
		.badge { display: inline-block; padding: 2px 8px; border-radius: 10px;
		         font-size: 11px; font-weight: 600; }
		.badge-success { background: #dcfce7; color: #166534; }
		.badge-error { background: #fee2e2; color: #991b1b; }
		.badge-info { background: #dbeafe; color: #1e40af; }
		.progress-bar { background: #e2e8f0; border-radius: 8px; height: 24px;
		                overflow: hidden; margin-top: 12px; }
		.progress-fill { background: linear-gradient(90deg, #3b82f6, #8b5cf6); height: 100%;
		                 display: flex; align-items: center; justify-content: flex-end;
		                 padding-right: 10px; color: white; font-size: 12px; font-weight: 600; }
		.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
		@media (max-width: 768px) { .two-col { grid-template-columns: 1fr; } }
		.feature-card { display:block; background:white; border:1px solid #e2e8f0; border-radius:8px;
		                 padding:16px; text-decoration:none !important; transition:all .15s;
		                 box-shadow:0 1px 2px rgba(0,0,0,0.04); }
		.feature-card:hover { border-color:#3b82f6; transform:translateY(-2px);
		                       box-shadow:0 4px 12px rgba(59,130,246,0.15); text-decoration:none; }
		.fc-icon { font-size:28px; margin-bottom:8px; }
		.fc-title { font-size:14px; font-weight:600; color:#1e293b; margin-bottom:4px; }
		.fc-desc { font-size:11px; color:#64748b; line-height:1.4; }
	</style>

	<div class="ai-dash">
		<div class="panel" style="background: linear-gradient(135deg,#eef2ff,#f0f9ff);">
			<h3 style="border:none;margin-bottom:8px;">🤖 AI Hub — TemizEl Kimya Yapay Zeka Merkezi</h3>
			<p style="color:#475569;margin:0 0 16px;font-size:13px;">
				Belge analizi, ticket otomasyonu, agent orkestrasyonu ve RAG tabanli bilgi erisimi tek merkezden.
			</p>
			<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;">
				<a href="/app/ai-ticket-assist" class="feature-card">
					<div class="fc-icon">🤖</div>
					<div class="fc-title">AI Ticket Assist</div>
					<div class="fc-desc">Ticket icin duygu, yonlendirme, benzer, taslak</div>
				</a>
				<a href="/app/document-workspace" class="feature-card">
					<div class="fc-icon">📄</div>
					<div class="fc-title">Belge Workspace</div>
					<div class="fc-desc">Yukle, parse et, siniflandir, ozetle, varlik cikar</div>
				</a>
				<a href="/app/document-compare" class="feature-card">
					<div class="fc-icon">🔀</div>
					<div class="fc-title">Belge Karsilastirma</div>
					<div class="fc-desc">Text diff + semantic comparison</div>
				</a>
				<a href="/app/doc-workflows" class="feature-card">
					<div class="fc-icon">⚙️</div>
					<div class="fc-title">Workflow Runner</div>
					<div class="fc-desc">Cok adimli dokuman workflow'lari</div>
				</a>
				<a href="/app/ai-prompt-library" class="feature-card">
						<div class="fc-icon">📝</div>
						<div class="fc-title">Prompt Library</div>
						<div class="fc-desc">Yeniden kullanilabilir prompt sablonlari + test</div>
					</a>
					<a href="/app/ai-agent-builder" class="feature-card">
						<div class="fc-icon">🛠️</div>
						<div class="fc-title">Agent Builder</div>
						<div class="fc-desc">No-code AI agent olusturucu</div>
					</a>
					<a href="/app/ai-knowledge-base" class="feature-card">
						<div class="fc-icon">📚</div>
						<div class="fc-title">Knowledge Base (RAG)</div>
						<div class="fc-desc">Belge ve ticket bilgi tabani + soru-cevap</div>
					</a>
					<a href="/app/ai-chat" class="feature-card">
						<div class="fc-icon">💬</div>
						<div class="fc-title">AI Chat</div>
						<div class="fc-desc">Multi-turn AI sohbet (agent + RAG destekli)</div>
					</a>
					<a href="#" onclick="frappe.set_route('Form','HD AI Settings');return false;" class="feature-card">
					<div class="fc-icon">🔧</div>
					<div class="fc-title">AI Ayarlari</div>
					<div class="fc-desc">Gemini, LlamaParse, butce, limitler</div>
				</a>
				<a href="#" onclick="frappe.set_route('List','HD AI Log');return false;" class="feature-card">
					<div class="fc-icon">📋</div>
					<div class="fc-title">AI Loglari</div>
					<div class="fc-desc">Tum API cagrilari, token, maliyet</div>
				</a>
				<a href="#" onclick="frappe.set_route('List','HD Document Workflow');return false;" class="feature-card">
					<div class="fc-icon">📐</div>
					<div class="fc-title">Workflow Sablonlari</div>
					<div class="fc-desc">MSDS, Sikayet, Sozlesme, Sertifika</div>
				</a>
			</div>
		</div>

		<div class="stat-grid">
			<div class="stat-card primary">
				<div class="stat-label">Toplam API Cagrisi</div>
				<div class="stat-value">${(s.total_calls || 0).toLocaleString('tr-TR')}</div>
			</div>
			<div class="stat-card">
				<div class="stat-label">Toplam Token</div>
				<div class="stat-value">${(s.total_tokens || 0).toLocaleString('tr-TR')}</div>
			</div>
			<div class="stat-card success">
				<div class="stat-label">Toplam Maliyet</div>
				<div class="stat-value">$${(s.total_cost || 0).toFixed(4)}</div>
			</div>
			<div class="stat-card warning">
				<div class="stat-label">Bu Ay Maliyet</div>
				<div class="stat-value">$${(s.this_month_cost || 0).toFixed(4)}</div>
				${s.budget ? `<div style="font-size:10px;color:#64748b;margin-top:4px;">Butce: $${s.budget.toFixed(2)}</div>` : ''}
			</div>
			<div class="stat-card" style="border-color: ${successColor};">
				<div class="stat-label">Basari Orani</div>
				<div class="stat-value" style="color: ${successColor};">${stats.success_rate}<span class="stat-suffix">%</span></div>
			</div>
			<div class="stat-card">
				<div class="stat-label">Ort. Yanit Suresi</div>
				<div class="stat-value">${Math.round(stats.avg_duration_ms || 0)}<span class="stat-suffix">ms</span></div>
			</div>
			<div class="stat-card danger">
				<div class="stat-label">Hata Sayisi</div>
				<div class="stat-value">${s.errors || 0}</div>
			</div>
		</div>

		<div class="panel">
			<h3>📊 Donem Aktivitesi</h3>
			<div class="stat-grid">
				<div class="stat-card">
					<div class="stat-label">Bugun</div>
					<div class="stat-value">${counts.today || 0}</div>
				</div>
				<div class="stat-card">
					<div class="stat-label">Bu Hafta</div>
					<div class="stat-value">${counts.this_week || 0}</div>
				</div>
				<div class="stat-card">
					<div class="stat-label">Bu Ay</div>
					<div class="stat-value">${counts.this_month || 0}</div>
				</div>
			</div>
		</div>

		${s.budget ? `
		<div class="panel">
			<h3>💰 Aylik Butce Kullanimi</h3>
			<div class="progress-bar">
				<div class="progress-fill" style="width: ${Math.min(budgetPct, 100)}%;">
					${budgetPct.toFixed(1)}%
				</div>
			</div>
			<p style="margin-top:12px;color:#64748b;font-size:13px;">
				$${s.this_month_cost.toFixed(4)} kullanildi / $${s.budget.toFixed(2)} butce
				${budgetPct >= 90 ? '<span style="color:#dc2626;font-weight:600;"> ⚠️ Limit yaklasiyor</span>' : ''}
			</p>
		</div>
		` : ''}

		<div class="two-col">
			<div class="panel">
				<h3>🎯 Islem Tiplerine Gore Kullanim (Bu Ay)</h3>
				${ops.length > 0 ? `
				<table class="ai-table">
					<thead>
						<tr>
							<th>Islem</th>
							<th style="text-align:right;">Sayi</th>
							<th style="text-align:right;">Token</th>
							<th style="text-align:right;">Maliyet</th>
						</tr>
					</thead>
					<tbody>
						${ops.map(op => `
							<tr>
								<td><strong>${op.operation}</strong></td>
								<td style="text-align:right;">${op.count}</td>
								<td style="text-align:right;">${(op.tokens || 0).toLocaleString('tr-TR')}</td>
								<td style="text-align:right;">$${(op.cost || 0).toFixed(6)}</td>
							</tr>
						`).join('')}
					</tbody>
				</table>
				` : '<p style="color:#64748b;">Bu ay henuz islem kaydedilmemis.</p>'}
			</div>

			<div class="panel">
				<h3>⚠️ Son Hatalar</h3>
				${errors.length > 0 ? `
				<table class="ai-table">
					<thead>
						<tr>
							<th>Islem</th>
							<th>Ticket</th>
							<th>Hata</th>
						</tr>
					</thead>
					<tbody>
						${errors.slice(0, 8).map(err => `
							<tr>
								<td><span class="badge badge-error">${err.operation}</span></td>
								<td>${err.ticket ? `<a href="/helpdesk/tickets/${err.ticket}">#${err.ticket}</a>` : '-'}</td>
								<td style="font-size:11px;">${(err.error_message || '').substring(0, 80)}</td>
							</tr>
						`).join('')}
					</tbody>
				</table>
				` : '<p style="color:#16a34a;">✓ Hata yok</p>'}
			</div>
		</div>

		<div class="panel">
			<h3>⚡ Hizli Islemler</h3>
			<div style="display: flex; gap: 12px; flex-wrap: wrap;">
				<button class="btn btn-primary btn-sm" id="ai-test-gemini">Gemini Test</button>
				<button class="btn btn-default btn-sm" id="ai-gen-digest">Haftalik Digest Olustur</button>
				<button class="btn btn-default btn-sm" id="ai-gen-monthly">Aylik Rapor Olustur</button>
				<button class="btn btn-default btn-sm" id="ai-reset-stats">Istatistikleri Sifirla</button>
			</div>
			<div id="action-result" style="margin-top: 16px;"></div>
		</div>

		<div class="panel">
			<h3>📚 API Endpoint'leri</h3>
			<table class="ai-table">
				<thead><tr><th>Ozellik</th><th>Endpoint</th></tr></thead>
				<tbody>
					<tr><td>Gemini Test</td><td><code>helpdesk.llm_integration.test_gemini_connection</code></td></tr>
					<tr><td>Haftalik Digest</td><td><code>helpdesk.llm_integration.generate_digest_now</code></td></tr>
					<tr><td>Aylik Rapor</td><td><code>helpdesk.llm_advanced.generate_monthly_report_now</code></td></tr>
					<tr><td>Benzer Ticket Bul</td><td><code>helpdesk.llm_advanced.find_similar_tickets</code></td></tr>
					<tr><td>Duygu Analizi</td><td><code>helpdesk.llm_advanced.analyze_sentiment</code></td></tr>
					<tr><td>Akilli Yonlendirme</td><td><code>helpdesk.llm_advanced.suggest_routing</code></td></tr>
					<tr><td>Yanit Taslagi</td><td><code>helpdesk.llm_advanced.draft_response</code></td></tr>
					<tr><td>KB Makale Olustur</td><td><code>helpdesk.llm_advanced.generate_kb_article</code></td></tr>
					<tr><td>Kok Neden Analizi</td><td><code>helpdesk.llm_advanced.suggest_root_cause</code></td></tr>
				</tbody>
			</table>
		</div>
	</div>
	`;

	$('#ai-dashboard-content').html(html);

	// Bind quick action buttons
	$('#ai-test-gemini').on('click', () => runAction('helpdesk.llm_integration.test_gemini_connection'));
	$('#ai-gen-digest').on('click', () => runAction('helpdesk.llm_integration.generate_digest_now'));
	$('#ai-gen-monthly').on('click', () => runAction('helpdesk.llm_advanced.generate_monthly_report_now'));
	$('#ai-reset-stats').on('click', () => {
		frappe.confirm('Tum istatistikleri sifirlamak istediginize emin misiniz?', () => {
			runAction('helpdesk.llm_logger.reset_stats');
		});
	});
}

function runAction(method) {
	const $result = $('#action-result');
	$result.html('<div class="text-muted"><i class="fa fa-spinner fa-spin"></i> Calistiriliyor...</div>');

	frappe.call({
		method: method,
		callback: function(r) {
			let resultText = '';
			if (typeof r.message === 'object') {
				resultText = '<pre style="background:#f1f5f9;padding:12px;border-radius:6px;font-size:11px;max-height:200px;overflow:auto;">' +
				             JSON.stringify(r.message, null, 2) + '</pre>';
			} else {
				resultText = '<div class="text-success">' + (r.message || 'Tamamlandi') + '</div>';
			}
			$result.html(resultText);
			frappe.show_alert({ message: 'Islem tamamlandi', indicator: 'green' });

			// Refresh dashboard after 1 second
			setTimeout(() => {
				const page = $('.page-container').data('page');
				if (page) loadDashboard(page);
			}, 1000);
		},
		error: function(r) {
			$result.html('<div class="text-danger">Hata: ' + (r.message || 'Bilinmeyen hata') + '</div>');
		}
	});
}
