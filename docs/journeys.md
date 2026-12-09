# User journeys

Six journeys across two synthetic tenants: J1 to J5 at Bright Smile Dental, J6 across Bright Smile Dental and Glow Hair Studio. Each one is a demo script: run `uv run python scripts/reset_db.py`, start the API and the UI (see README), then follow the steps. The **Later** line shows where the journey goes as phases land. All names, emails and phone numbers are synthetic (`example.com`, `0300 0000xxx`).

Unless a step says otherwise, the form link is `?business=bright-smile-dental` and the inbox's Business selector is set to Bright Smile Dental.

Steps tagged with a story id (for example *(US-07)*) work once that story's PR is merged; untagged steps work in the walking skeleton.

## J1 New patient asks for a cleaning

1. Open the Submit Enquiry page. Name "Test Patient One", email `one@example.com`, phone `0300 0000123`, service Teeth cleaning, next Tuesday, morning. Message: "Hi, I'd like a cleaning, I haven't been in two years."
2. See the confirmation with a reference number.
3. Open Staff Inbox. The enquiry is at the top, status New; the New count went up by one.
4. Open it, move it to in_review, then to contacted with the note "Called, offered Tue 10:00". *(US-06, US-07)*
5. Move it to converted. The status control now offers nothing; the history shows four entries with actor and time. *(US-07, US-10)*

**Later:** Phase 1 extracts service and date and drafts the reply for approval. Phase 2 books the slot, which sets converted automatically and schedules a confirmation and reminder.

## J2 Vague enquiry that needs more information

1. Submit with phone only, no service, no date. Message: "Do you do anything for sensitive teeth?"
2. Move it to in_review, then awaiting_customer with the note "Asked which tooth and how long". *(US-07)*
3. Try to move it straight to converted. The control doesn't offer it; the API returns 409. *(US-08)*
4. Move it back to in_review ("customer called back"), then contacted. *(US-07)*

**Later:** Phase 1 flags the missing information and drafts the clarifying question. Phase 3 answers "do you do..." questions from approved knowledge with a citation.

## J3 Returning patient phones in

1. Acting as Receptionist, open Log enquiry. Channel phone, name "Test Patient One", phone `+92 300 0000123`, message "Wants a filling checked, tooth 26 feels rough." *(US-09)*
2. The enquiry appears with channel phone. Its customer is the same record as J1, matched by phone and name. *(US-03)*
3. The created event shows actor Receptionist, not customer. *(US-10)*
4. Filter the inbox by channel phone; only this one shows. *(US-05)*

**Later:** Phase 4 shows a full customer timeline with past appointments and suggests rebooking.

## J4 Emergency toothache

1. Submit with service Emergency appointment, today. Message: "Severe pain and swelling since last night, can't sleep."
2. In the inbox it sits among other new enquiries. Slice 1 has no urgency field, so staff spot it by service name. This gap is deliberate.
3. Acting as Dentist A, move it to in_review, then contacted with "Told to come in at 12:00". *(US-07)*

**Later:** Phase 1 classifies urgency and pins urgent enquiries to the top. The Emergency service already has `requires_staff_review = true`, which Phase 2 uses to block self-booking. The assistant never gives clinical advice; it routes to staff.

## J5 Spam, then a mistake undone

1. Submit a junk message from `promo@example.com`: "Cheap SEO services for your clinic!!!"
2. Try to close it without a reason. The UI asks for one. *(US-08)*
3. Close it with reason spam. *(US-08)*
4. Realise it was a real patient's message pasted badly. Reopen to in_review; the UI requires a note. *(US-08)*
5. The history shows created, closed (spam), reopened, each with actor and note. *(US-10)*

**Later:** Phase 1 treats message text as untrusted input. A message that tries to instruct the assistant is flagged, never obeyed.

## J6 Two businesses, one system

1. Open the Submit Enquiry page with `?business=glow-hair-studio`. The service list shows Haircut, Hair colour, Blow-dry, Manicure and Bridal trial, with no dental services.
2. Submit as "Test Patient One" with the same email as J1, `one@example.com`, asking for a colour appointment.
3. In the inbox, set Business to Glow Hair Studio. Only salon enquiries show; "Acting as" lists Front desk, Stylist A and Stylist B.
4. The new enquiry's customer is a new salon customer, not the dental patient from J1.
5. Switch Business back to Bright Smile Dental. The salon enquiry is not in the list or the counts.
6. In the API docs (`http://127.0.0.1:8000/docs`), call `GET /api/v1/enquiries` with `X-Tenant: bright-smile-dental`. The salon enquiry is not there. *(Opening it by id returns 404 once US-06 adds the detail route.)*

**Later:** Phase 3 shows each business answering only from its own price list and policies. Phase 6 removes the selector: staff see only the business they belong to.
