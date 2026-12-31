# Cancel Customer Payment Import

> **Module:** `ssi_customer_payment_import`\
> **Model:** `customer_payment_import`\
> **Menu:** Financial Accounting > Account Receivable > Customer Payment Imports\
> **Actor:** user in group `Customer Payment Import — Validator`\
> **State:** `draft` | `confirm` | `done` → `queue_cancel`\
> **Requires:** `01-create`

## Pre-Condition

- **Record:** Status is **Draft**, **Waiting for Approval**, or **Done**.
- **Config:** An active `policy.template` grants `cancel_ok` for that state to the
  actor's group.
- **Access:** User is in group _Customer Payment Import — Validator_.

## Flow

1. Open the **Financial Accounting > Account Receivable > Customer Payment Imports**
   menu.
2. Open the record to cancel.
3. Click the **Cancel** button.
4. In the wizard that appears, select the **Cancellation Reason**.
5. Click **Confirm**.
6. Click **OK** on the confirmation dialog.

## Post-Condition

- Status changes to **Queue Cancel**, and one background job per Import Data line that
  already has a linked Customer Payment is enqueued to cancel that payment.
- Each of those payments is cancelled after its reconciliations are released, so the
  invoices it had been matched to become open again by the amount that payment covered.
  Reconciliations of other payments on the same invoices stay untouched.
- Once every job has finished, the import automatically moves to **Cancelled** — see
  `11-auto-cancel`.
