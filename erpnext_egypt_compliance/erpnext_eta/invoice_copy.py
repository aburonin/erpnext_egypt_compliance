ETA_SUBMISSION_FIELDS = (
    "eta_status",
    "eta_cancellation_reason",
    "eta_submission_id",
    "eta_uuid",
    "eta_hash_key",
    "eta_long_key",
    "eta_signature",
    "eta_signature_date",
    "eta_signature_time",
)


def clear_copied_eta_submission(doc, method=None):
    if not (doc.amended_from or doc.is_return):
        return

    # Protect imports and alternate copy paths as well as the standard UI mapper.
    for field in ETA_SUBMISSION_FIELDS:
        if doc.meta.has_field(field):
            doc.set(field, None)
    doc.set("custom_eta_more_details", [])
    doc.set("eta_exchange_rate", doc.meta.get_field("eta_exchange_rate").default)
