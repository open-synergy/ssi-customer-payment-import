# Confirm Customer Payment Import

> **Module:** `ssi_customer_payment_import`\
> **Model:** `customer_payment_import`\
> **Menu:** Financial Accounting > Account Receivable > Customer Payment Imports\
> **Actor:** user in group `Customer Payment Import — User`\
> **State:** `draft` → `confirm`\
> **Requires:** `01-create`

## Pre-Condition

- **Record:** Status is **Draft**.
- **Config:** An active `policy.template` for this model grants `confirm_ok` for state
  `draft` to the actor's group.
- **Config:** An active `approval.template` for this model matches this record and has
  at least one approver level.
- **Data:** **Account** is filled whenever **Type** restricts the destination accounts
  (a non-empty Account Domain, a Manual account list, or Python Code that returns
  accounts).
- **Access:** User is in group _Customer Payment Import — User_.

## Flow

1. Open the **Financial Accounting > Account Receivable > Customer Payment Imports**
   menu.
2. Open the record to confirm.
3. Click the **Confirm** button.
4. Click **OK** on the confirmation dialog.

## Post-Condition

- Status changes to **Waiting for Approval**.
- Approval records are created for each approver level defined by the approval template.
