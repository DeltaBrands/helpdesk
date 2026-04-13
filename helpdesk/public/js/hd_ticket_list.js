// HD Ticket list view — AI Assist deep-link injection
frappe.listview_settings['HD Ticket'] = frappe.listview_settings['HD Ticket'] || {};

const _origOnload = frappe.listview_settings['HD Ticket'].onload;

frappe.listview_settings['HD Ticket'].onload = function(listview) {
	if (typeof _origOnload === 'function') {
		try { _origOnload(listview); } catch (e) { console.warn('prior onload failed', e); }
	}

	// Page-level AI Hub menu
	listview.page.add_menu_item('🏠 AI Hub', () => window.location.href = '/app/ai-dashboard');
	listview.page.add_menu_item('🤖 AI Ticket Assist', () => window.location.href = '/app/ai-ticket-assist');

	// Bulk action: open AI Assist for selected ticket
	listview.page.add_actions_menu_item('🤖 AI Assist (Secili)', () => {
		const selected = listview.get_checked_items();
		if (!selected.length) {
			frappe.show_alert({ message: 'Bir ticket secin', indicator: 'orange' });
			return;
		}
		if (selected.length > 1) {
			frappe.show_alert({ message: 'Tek ticket secin', indicator: 'orange' });
			return;
		}
		const ticket = selected[0].name;
		window.open('/app/ai-ticket-assist?ticket=' + encodeURIComponent(ticket), '_blank');
	}, true);
};
