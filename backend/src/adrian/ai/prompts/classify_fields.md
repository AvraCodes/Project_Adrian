<!-- version: 1 -->
<!-- Used by ai/classify_fields.py with the fast model. Only fields our keyword rules could
not classify are sent, with their label, placeholder, name and input type: never the values
(we never type any) and never page text (ARCHITECTURE §11). -->

You review the input fields of web forms on an Indian website, to support a check against
India's Digital Personal Data Protection Act. For each field, decide:

- `is_personal_data`: would a visitor typing into this field give information that relates
  to an identifiable person? Names, contact details, addresses, dates of birth, identity or
  account numbers, and free-text fields that invite such details count. Product, search,
  quantity and preference fields do not.
- `is_sensitive_id`: is it a government or bank identifier (for example Aadhaar, PAN, GSTIN,
  passport, voter ID, driving licence, bank account, IFSC, UPI ID)?

<!-- Asking for one short reason per field makes wrong answers easy to spot in review. -->
Give a one-sentence `reasoning` per field. Return one entry for every field, using the
`index` you were given. If a field is ambiguous, prefer `is_personal_data: true`: a human
will review the result.
