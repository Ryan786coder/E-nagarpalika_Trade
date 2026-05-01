import frappe

@frappe.whitelist()
def validate_upload_documents(doc):
    print("validation function called",doc)
    for row in doc.upload_documents:
        print(row.document)
        print(row.attachment)
        
    pass