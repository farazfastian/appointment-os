# Customers: rules and stories

Module `app/modules/customers`: people who contact a business. Index: [SPEC.md](../../SPEC.md).

## Matching rule

A new enquiry links to an existing customer of the same business by email (case-insensitive), or by phone only when the name also matches. Otherwise a new customer is created. Matching never changes the stored customer and never crosses businesses.

## Stories

Each story is a GitHub Issue. Each Given/When/Then line names the test that proves it. State: **Done** (merged), **Planned**, **Later** (deferred until after the AI phases; this is a learning POC, so only what the AI phases need is built now).

### US-03 Recognise a returning customer · Done

- Given a customer with `a@example.com`, when an enquiry arrives with `A@Example.com`, then it links to that customer. `test_match_by_email_case_insensitive`
- Given no email match but the same phone in another format and the same name, then it links by phone; given the same phone but a different name, then a new customer is created. `test_match_by_phone_and_name`, `test_same_phone_different_name_creates_customer`
- Given no match, then a new customer is created. `test_creates_customer_when_no_match`
- Given a match, then the customer's stored details are not changed by the new enquiry. `test_matched_customer_details_not_overwritten`
- Given the same email in another business, then a new customer is created; matching never crosses businesses. `test_customer_matching_stays_within_business`
- Given a match or a new customer, then the audit trail records `customer.matched` (with `matched_by`) or `customer.created`, with no names or contacts. `test_match_is_audited_without_personal_data`
