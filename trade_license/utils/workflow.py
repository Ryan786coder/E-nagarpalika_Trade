import frappe
from frappe.utils import now
from frappe import _
import datetime
import json
from frappe.utils.file_manager import save_file

@frappe.whitelist()
def get_workflow_state(roles=None):
    allowed_state = frappe.get_all(
        "Workflow Document State",
        filters={
            "parent": "Trade Registration",
            "allow_edit": ["in", roles]
        },
        pluck="state",
        order_by="idx asc"
    )
    return allowed_state

@frappe.whitelist()
def get_action(doctype=None,docname=None):
    from frappe.model.workflow import get_transitions

    doc = frappe.get_doc(doctype, docname)
    transitions = get_transitions(doc)
    seen = set()
    actions = []
    for row in transitions:
        # actions.append(row.get("action"))
        action = row.get("action")
        if action and action not in seen:
            seen.add(action)
            actions.append(action)
    return actions

@frappe.whitelist()
def update_document_status(
    doctype=None,
    doc_name=None,
    action=None,
    attachments=None,
    remarks=None,
    document_actions=None,
    uploaded_files=None,
    trade_items=None,
    flag_itm=None,
    current_status=None,
):
    from frappe.model.workflow import apply_workflow

    if not remarks:
        frappe.throw(_("Remarks required for updation"))

    doc = frappe.get_doc(doctype, doc_name)
    apply_workflow(doc, action)
    
    #to save the attachments approvals
    if document_actions:
        if isinstance(document_actions, str):  
            document_actions = json.loads(document_actions)

        for row_action in document_actions:
            for child in doc.upload_documents:
                if child.name == row_action["name"]:
                    action_doc = row_action.get("action")
                    remark_doc = row_action.get("remarks", "").strip()

                   
                    if action_doc == "Rejected" and not remark_doc:
                        frappe.throw(f'Remarks are mandatory for rejected document: {child.gov_id}')
                        
                    if action_doc == "Rejected" and action == "Approve":
                        frappe.throw(f'Cannot Approve for rejected document: {child.gov_id}')
                        
                    if action_doc == "Pending":
                        frappe.throw(f"Action cannot be 'Pending' for document: {child.gov_id}")


                    child.action = action_doc
                    child.remarks = remark_doc


    if uploaded_files:
        uploaded_files = json.loads(uploaded_files) 
        for uploaded_file in uploaded_files:
             for child in doc.upload_documents:
                  if child.name == uploaded_file.get('field_name') :
                    file_obj = uploaded_file.get('file_url') 
                    if not file_obj:
                        frappe.throw(_("No file data available"))
                        
                    child.attachment = file_obj
                        
    if flag_itm is not None: 
        flag_itm = int(flag_itm)         
        if flag_itm == 1:
            item_fees_total = 0  
            service_charge_total = 0  

            existing_item_codes = [item.item_code for item in doc.get('trade_items', [])]
            
            
            
            if trade_items:
                trade_items = json.loads(trade_items)

                for item in trade_items:
                    item_code = item.get('item_code')
                    
                    rate = float(item.get('rate', 0))  
                    quantity = int(item.get('quantity', 0))  
                    service_charge = float(item.get('service_charge', 0))  

                    item_fee = rate * quantity  

                    item_fees_total += item_fee
                    service_charge_total += service_charge

                    if item_code in existing_item_codes:
                        continue  

                    doc.append('trade_items', {
                        'item_code': item.get('item_code'),
                        'description': item.get('description'),
                        'description_in_hindi': item.get('description_in_hindi'),
                        'rate': item.get('rate'),
                        'quantity': item.get('quantity'),
                        'service_charge': item.get('service_charge'),
                        'service_amount': item.get('service_charge'),
                        'total_amount': item.get('total_amount') 
                    })

            total_amount = item_fees_total + service_charge_total

            doc.set('item_fees', item_fees_total)
            doc.set('service_charge', service_charge_total)
            doc.set('total_amount', total_amount)

        

    user_name = frappe.db.get_value("User", frappe.session.user, "username")
    user_id = user_name if user_name else frappe.db.get_value("User", frappe.session.user, "mobile_no")
    if attachments:
        doc.append(
            "application_status",
            {
                "attachment": attachments,
                "remark": remarks,
                "user_id": frappe.session.user,
                "action_by" : user_id,
                "submittedcomment_datetime": now(),
                "status": doc.workflow_state,
                "updated_date": datetime.datetime.now()
            },
        )
    if not attachments:
        doc.append(
            "application_status",
            {
                "attachment": None,
                "remark": remarks,
                "user_id": frappe.session.user,
                "action_by" : user_id,
                "submittedcomment_datetime": now(),
                "status": doc.workflow_state,
                "updated_date": datetime.datetime.now()
            },
        )

    doc.save()
    
    
    
@frappe.whitelist()
def update_document_status_for_ulb(
    doctype=None,
    doc_name=None,
    action=None,
    attachments=None,
    remarks=None,
):
    from frappe.model.workflow import apply_workflow

    if not remarks:
        frappe.throw(_("Remarks required for updation"))

    doc = frappe.get_doc(doctype, doc_name)
    apply_workflow(doc, action)
    
   

    if attachments:
        try:
            attachments = json.loads(attachments)
        except json.JSONDecodeError:
            frappe.throw(_("Invalid attachment data"))
    else:
        attachments = []
        


    for attachment in attachments:
        doc.append(
            "application_status",
            {
                "attachment": attachment.get('file_url'),
                "remark": remarks,
                "user_id": frappe.session.user,
                "action_by" : frappe.db.get_value("User",frappe.session.user,"username") or "",
                "submittedcomment_datetime": now(),
                "status": doc.workflow_state,
                "updated_date": datetime.datetime.now()
            },
        )
    if not attachments:
        doc.append(
            "application_status",
            {
                "attachment": None,
                "remark": remarks,
                "user_id": frappe.session.user,
                "action_by" : frappe.db.get_value("User",frappe.session.user,"username") or "",
                "submittedcomment_datetime": now(),
                "status": doc.workflow_state,
                "updated_date": datetime.datetime.now()
            },
        )

    doc.save()
    
    