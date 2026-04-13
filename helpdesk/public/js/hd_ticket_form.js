frappe.ui.form.on('HD Ticket', {
    refresh(frm) {
        if (!frm.doc.name || frm.is_new()) return;

        const group = 'AI';

        frm.add_custom_button(__('🤖 AI Assist'), () => {
            const url = `/app/ai-ticket-assist?ticket=${encodeURIComponent(frm.doc.name)}`;
            window.open(url, '_blank');
        }, group);

        const call_and_show = (title, method) => {
            frappe.dom.freeze(__('Running {0}...', [title]));
            frappe.call({
                method: method,
                args: { ticket_name: frm.doc.name },
            }).always(() => {
                frappe.dom.unfreeze();
            }).then((r) => {
                const data = (r && r.message) || {};
                let body;
                try {
                    body = `<pre style="white-space:pre-wrap;max-height:500px;overflow:auto">${frappe.utils.escape_html(JSON.stringify(data, null, 2))}</pre>`;
                } catch (e) {
                    body = frappe.utils.escape_html(String(data));
                }
                frappe.msgprint({
                    title: __(title),
                    message: body,
                    indicator: 'blue',
                    wide: true,
                });
            }).catch((err) => {
                frappe.msgprint({
                    title: __('Error'),
                    message: frappe.utils.escape_html((err && err.message) || 'Request failed'),
                    indicator: 'red',
                });
            });
        };

        frm.add_custom_button(__('😊 Sentiment'), () => {
            call_and_show('Sentiment', 'helpdesk.llm_advanced.analyze_sentiment');
        }, group);

        frm.add_custom_button(__('🎯 Routing'), () => {
            call_and_show('Routing', 'helpdesk.llm_advanced.suggest_routing');
        }, group);

        frm.add_custom_button(__('✍️ Draft Response'), () => {
            call_and_show('Draft Response', 'helpdesk.llm_advanced.draft_response');
        }, group);
    },
});
