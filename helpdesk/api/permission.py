import frappe


def has_app_permission() -> bool:
    """Check if the user has permission to access the helpdesk app.

    Grants access to:
    - Administrator
    - Users with Agent, Agent Manager, or System Manager roles
    - Customers who have raised tickets (matched by email)
    """
    user = frappe.session.user

    if user == "Administrator":
        return True

    if user == "Guest":
        return False

    roles = frappe.get_roles(user)
    allowed_roles = {"Agent", "Agent Manager", "System Manager"}
    if allowed_roles.intersection(roles):
        return True

    # Customer access: users who have raised tickets
    if frappe.db.exists("HD Ticket", {"raised_by": user}):
        return True

    return False
