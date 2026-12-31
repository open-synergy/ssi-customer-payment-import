# Copyright 2026 OpenSynergy Indonesia
# Copyright 2026 PT. Simetri Sinergi Indonesia
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import base64
import io

import openpyxl
from odoo_yaml_test import YamlTransactionCase

from odoo.exceptions import UserError
from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestCustomerPaymentImport(YamlTransactionCase):
    """Cover the ``customer_payment_import`` document and its lines."""

    def test_customer_payment_import(self):
        """Run the ``customer_payment_import`` YAML scenario."""
        self.run_yaml_scenario("test_data_customer_payment_import.yaml")

    # -------------------------------------------------------------------
    # Cases not expressible in YAML (building binary XLSX content with
    # openpyxl needs real loops/objects, and the return value of the
    # wizard-opener actions is discarded by YAML's `call` action).
    # -------------------------------------------------------------------

    def _create_type(self, code, **extra_values):
        """Create a ``customer_payment_import_type`` with base columns.

        :param code: unique ``code`` value for the type
        :param extra_values: additional vals overriding/extending the
            base column mapping
        :return: ``customer_payment_import_type`` record
        """
        values = {
            "name": "Python Test Type %s" % code,
            "code": code,
            "date_column": "date",
            "partner_bank_account_column": "account_number",
            "amount_column": "amount",
        }
        values.update(extra_values)
        return self.env["customer_payment_import_type"].create(values)

    def _create_bank_journal(self, name):
        """Create a bank ``account.journal`` with the given name.

        :param name: journal name
        :return: ``account.journal`` record
        """
        return self.env["account.journal"].create({"name": name, "type": "bank"})

    def test_load_data_xlsx(self):
        """``action_load_data`` reads rows from an XLSX import file.

        Pure Python -- trigger P10 (L-09, L-10, L-11: the fixture
        builds a real binary ``.xlsx`` file with ``openpyxl`` and
        base64-encodes it, which the YAML ``EVAL:`` whitelist cannot
        express -- no loops, no ``import``, so ``openpyxl`` is out of
        reach).
        """
        ctype = self._create_type(
            code="PYTT-XLSX",
            file_type="xlsx",
            communication_column="description",
        )
        journal = self._create_bank_journal("Test Journal XLSX")

        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(["date", "account_number", "amount", "description"])
        sheet.append(["2026-03-04", "8888888888", 200000, "XLSX Payment A"])
        sheet.append(["2026-03-05", "9999999999", 310000, "XLSX Payment B"])
        buffer = io.BytesIO()
        workbook.save(buffer)

        import_doc = self.env["customer_payment_import"].create(
            {
                "type_id": ctype.id,
                "journal_id": journal.id,
                "import_file": base64.b64encode(buffer.getvalue()),
                "import_file_name": "sample.xlsx",
            }
        )
        import_doc.action_load_data()

        self.assertEqual(len(import_doc.data_ids), 2)
        first_line = import_doc.data_ids.sorted("sequence")[0]
        row = first_line._get_row_data()
        self.assertEqual(row.get("account_number"), "8888888888")
        self.assertEqual(row.get("amount"), 200000)
        self.assertEqual(row.get("description"), "XLSX Payment A")

    def test_action_open_ignore_wizard_returns_scoped_action_window(self):
        """``action_open_ignore_wizard`` returns a scoped act_window dict.

        Pure Python -- trigger P1 (L-01, L-02: ``action: call`` YAML
        discards the method's return value, and every YAML assert
        target is a dotted ``getattr`` on a registry record, so the
        ``ir.actions.act_window`` dict itself cannot be inspected from
        YAML).

        Builds a data line directly in ``error`` state, without
        running ``action_load_data``, then asserts the wizard action
        points at the ignore-reason wizard model, opens as a dialog,
        and is pre-scoped to this data line via
        ``context["default_data_id"]``.
        """
        ctype = self._create_type(code="PYTT-IGW")
        journal = self._create_bank_journal("Test Journal Ignore Wizard")
        import_doc = self.env["customer_payment_import"].create(
            {"type_id": ctype.id, "journal_id": journal.id}
        )
        data_line = self.env["customer_payment_import.data"].create(
            {
                "import_id": import_doc.id,
                "sequence": 1,
                "state": "error",
                "error_message": "Sample error for ignore wizard action test",
            }
        )

        action = data_line.action_open_ignore_wizard()

        self.assertEqual(action["res_model"], "ignore_customer_payment_import_data")
        self.assertEqual(action["target"], "new")
        self.assertEqual(action["context"]["default_data_id"], data_line.id)

    def test_action_open_edit_data_wizard_returns_scoped_action_window(self):
        """``action_open_edit_data_wizard`` returns a scoped act_window.

        Pure Python -- trigger P1 (L-01, L-02: ``action: call`` YAML
        discards the method's return value, and every YAML assert
        target is a dotted ``getattr`` on a registry record, so the
        ``ir.actions.act_window`` dict itself cannot be inspected from
        YAML).

        Builds a data line directly in ``error`` state, without
        running ``action_load_data``, then asserts the wizard action
        points at the edit-data wizard model, opens as a dialog, and
        is pre-scoped to this data line via
        ``context["default_data_id"]``.
        """
        ctype = self._create_type(code="PYTT-EDW")
        journal = self._create_bank_journal("Test Journal Edit Data Wizard")
        import_doc = self.env["customer_payment_import"].create(
            {"type_id": ctype.id, "journal_id": journal.id}
        )
        data_line = self.env["customer_payment_import.data"].create(
            {
                "import_id": import_doc.id,
                "sequence": 1,
                "state": "error",
                "error_message": "Sample error for edit data wizard action test",
                "data": '{"emp": "OLD"}',
            }
        )

        action = data_line.action_open_edit_data_wizard()

        self.assertEqual(action["res_model"], "edit_customer_payment_import_data")
        self.assertEqual(action["target"], "new")
        self.assertEqual(action["context"]["default_data_id"], data_line.id)

    def _create_failed_job_data_line(self, code):
        """Build a data line with a real, previously-``failed`` job.

        Pure Python -- trigger P1 (L-01: ``with_delay()._process_payment()``
        chains two method calls into one expression -- ``with_delay()``
        returns a delayable, and only then is ``_process_payment``
        called on it -- which YAML's ``call`` action cannot express,
        since it only supports a single ``target.method(*args,
        **kwargs)`` dispatch, not chaining).

        Enqueues the job without ``queue_job__no_delay``, so
        ``with_delay()`` genuinely stores a ``queue.job`` record
        (state ``pending``) instead of running the job body inline.
        The job is then flipped to ``failed`` directly -- ``state``
        is not one of ``queue.job``'s protected fields, so this does
        not need the ``EDIT_SENTINEL`` bypass -- to simulate a data
        line whose previous processing attempt failed.

        :param code: unique ``code`` value for the fixture type
        :return: tuple of (data line, its ``queue.job`` record)
        """
        ctype = self._create_type(code=code)
        journal = self._create_bank_journal("Test Journal %s" % code)
        import_doc = self.env["customer_payment_import"].create(
            {"type_id": ctype.id, "journal_id": journal.id}
        )
        data_line = self.env["customer_payment_import.data"].create(
            {"import_id": import_doc.id, "sequence": 1}
        )
        job = data_line.with_delay(description="Test job %s" % code)._process_payment()
        job_record = job.db_record()
        job_record.write({"state": "failed"})
        data_line.write(
            {
                "state": "error",
                "error_message": "Sample error before retry/ignore",
                "queue_job_id": job_record.id,
            }
        )
        return data_line, job_record

    def test_retry_requeues_existing_failed_job(self):
        """``action_retry`` requeues an existing ``failed`` job.

        Pure Python -- trigger P1 (L-01: fixture needs
        ``with_delay()._process_payment()`` chaining, see
        ``_create_failed_job_data_line``).

        The job is put back to ``pending`` (so the job runner picks
        it up again) and the line is reset to ``draft`` with no
        error message, without ``_retry`` ever calling
        ``_process_payment`` synchronously.
        """
        data_line, job_record = self._create_failed_job_data_line("PYTT-RETRYQ")

        data_line.action_retry()

        self.assertEqual(job_record.state, "pending")
        self.assertEqual(data_line.state, "draft")
        self.assertFalse(data_line.error_message)

    def test_ignore_forces_existing_failed_job_done(self):
        """``action_ignore`` forces an existing ``failed`` job to ``done``.

        Pure Python -- trigger P1 (L-01: fixture needs
        ``with_delay()._process_payment()`` chaining, see
        ``_create_failed_job_data_line``).
        """
        data_line, job_record = self._create_failed_job_data_line("PYTT-IGNOREQ")
        data_line.ignore_reason = "Duplicate row, safe to ignore"

        data_line.action_ignore()

        self.assertEqual(data_line.state, "ignored")
        self.assertEqual(job_record.state, "done")

    def _create_failed_batch_job_data_line(self, code):
        """Build a data line whose ``failed`` job is only reachable
        through the import's done batch, not ``queue_job_id``.

        Pure Python -- trigger P1 (L-01: fixture needs
        ``with_delay()._process_payment()`` chaining, same limitation
        as ``_create_failed_job_data_line``).

        Mirrors ``_01_create_payment_on_queue_done``: creates the
        done batch via ``_create_job_batch_done`` and enqueues the
        job with ``job_batch`` in context, so the job ends up in
        ``import_id.done_queue_job_ids``. Unlike
        ``_create_failed_job_data_line``, ``queue_job_id`` on the
        line is deliberately left empty, simulating a row created
        before that field was tracked, or a failed write-back.

        :param code: unique ``code`` value for the fixture type
        :return: tuple of (data line, its ``queue.job`` record,
            the parent import document)
        """
        ctype = self._create_type(code=code)
        journal = self._create_bank_journal("Test Journal %s" % code)
        import_doc = self.env["customer_payment_import"].create(
            {"type_id": ctype.id, "journal_id": journal.id}
        )
        import_doc._create_job_batch_done()
        data_line = self.env["customer_payment_import.data"].create(
            {"import_id": import_doc.id, "sequence": 1}
        )
        job = (
            data_line.with_context(job_batch=import_doc.done_queue_job_batch_id)
            .with_delay(description="Test batch job %s" % code)
            ._process_payment()
        )
        job_record = job.db_record()
        job_record.write({"state": "failed"})
        data_line.write(
            {
                "state": "error",
                "error_message": "Sample error before ignore, batch lookup",
            }
        )
        return data_line, job_record, import_doc

    def test_ignore_finds_job_via_batch_when_queue_job_id_empty(self):
        """``action_ignore`` falls back to the done batch's jobs.

        Pure Python -- trigger P1 (L-01: fixture needs
        ``with_delay()._process_payment()`` chaining, see
        ``_create_failed_batch_job_data_line``).

        When ``queue_job_id`` is empty, ``_force_queue_job_done``
        looks up the matching job in ``import_id.done_queue_job_ids``
        by ``model_name`` and membership in ``records``, writes it
        back to ``queue_job_id``, and forces it to ``done``.
        """
        data_line, job_record, __ = self._create_failed_batch_job_data_line(
            "PYTT-IGNOREFB"
        )
        data_line.ignore_reason = "Duplicate row, safe to ignore"

        data_line.action_ignore()

        self.assertEqual(data_line.state, "ignored")
        self.assertEqual(job_record.state, "done")
        self.assertEqual(data_line.queue_job_id, job_record)

    def test_process_payment_unregistered_account_leaves_line_in_error(self):
        """``_process_payment`` on an unregistered account writes ``error``.

        Pure Python -- trigger P13 (L-26: YAML's ``expect_error`` runs
        the call inside a savepoint that gets rolled back once the
        expected exception is caught, so the ``_write_error_result``
        write ``_process_payment`` performs in its ``except`` block
        before re-raising would be lost if asserted via YAML). Same
        limitation already noted on "Edit raw data then retry resolves
        the line" in the YAML scenarios. Calling it directly here, with
        no savepoint around it, keeps the write visible for assertion.
        """
        ctype = self._create_type(code="PYTT-ERRLINE")
        journal = self._create_bank_journal("Test Journal PYTT-ERRLINE")
        import_doc = self.env["customer_payment_import"].create(
            {"type_id": ctype.id, "journal_id": journal.id}
        )
        import_doc.write({"state": "queue_done"})
        data_line = self.env["customer_payment_import.data"].create(
            {
                "import_id": import_doc.id,
                "sequence": 1,
                "data": '{"date": "2026-04-08", '
                '"account_number": "9990000099", "amount": "1000"}',
            }
        )

        with self.assertRaises(UserError):
            data_line._process_payment()

        self.assertEqual(data_line.state, "error")
        self.assertIn("No partner found", data_line.error_message)
        self.assertEqual(import_doc.state, "queue_done")

    def test_process_payment_ambiguous_usage_leaves_line_in_error(self):
        """``_process_payment`` on an ambiguous usage writes ``error``.

        Pure Python -- trigger P13 (L-26: YAML's ``expect_error`` runs
        the call inside a savepoint that gets rolled back once the
        expected exception is caught, so the ``_write_error_result``
        write ``_process_payment`` performs in its ``except`` block
        before re-raising would be lost if asserted via YAML). The
        YAML scenario "Usage Matching Method 'partner_bank' raises
        when the matched partner's bank accounts carry two mapped
        usages" already proves the ``UserError`` is raised with the
        right message; calling ``_process_payment`` directly here,
        with no savepoint around it, keeps the ``state='error'``
        write visible for assertion.
        """
        account_a = self.env["account.account"].create(
            {
                "name": "Piutang A - Ambiguous Usage P13",
                "code": "PYTT-USGA13",
                "user_type_id": self.env.ref("account.data_account_type_receivable").id,
                "reconcile": True,
            }
        )
        account_b = self.env["account.account"].create(
            {
                "name": "Piutang B - Ambiguous Usage P13",
                "code": "PYTT-USGB13",
                "user_type_id": self.env.ref("account.data_account_type_receivable").id,
                "reconcile": True,
            }
        )
        usage_a = self.env["res_partner_bank_usage"].create(
            {"name": "Uang Sekolah - Ambiguous Usage P13", "code": "PYTT-USGUA13"}
        )
        usage_b = self.env["res_partner_bank_usage"].create(
            {"name": "Uang Pangkal - Ambiguous Usage P13", "code": "PYTT-USGUB13"}
        )
        bank = self.env["res.bank"].create({"name": "Bank Ambiguous Usage P13"})
        journal_bank_account = self.env["res.partner.bank"].create(
            {
                "acc_number": "8300000098",
                "partner_id": self.env.company.partner_id.id,
                "bank_id": bank.id,
            }
        )
        journal = self.env["account.journal"].create(
            {
                "name": "Test Journal Ambiguous Usage P13",
                "type": "bank",
                "bank_account_id": journal_bank_account.id,
            }
        )
        partner = self.env["res.partner"].create(
            {"name": "Ambiguous Usage P13 Partner", "is_company": True}
        )
        partner_bank_a = self.env["res.partner.bank"].create(
            {
                "acc_number": "8300000096",
                "partner_id": partner.id,
                "usage_id": usage_a.id,
                "bank_id": bank.id,
            }
        )
        self.env["res.partner.bank"].create(
            {
                "acc_number": "8300000097",
                "partner_id": partner.id,
                "usage_id": usage_b.id,
                "bank_id": bank.id,
            }
        )
        ctype = self._create_type(
            code="PYTT-USGT13",
            usage_matching_method="partner_bank",
            account_mapping_ids=[
                (
                    0,
                    0,
                    {
                        "sequence": 10,
                        "usage_id": usage_a.id,
                        "account_id": account_a.id,
                    },
                ),
                (
                    0,
                    0,
                    {
                        "sequence": 20,
                        "usage_id": usage_b.id,
                        "account_id": account_b.id,
                    },
                ),
            ],
        )
        import_doc = self.env["customer_payment_import"].create(
            {"type_id": ctype.id, "journal_id": journal.id}
        )
        data_line = self.env["customer_payment_import.data"].create(
            {
                "import_id": import_doc.id,
                "sequence": 1,
                "data": '{"date": "2026-07-20", '
                '"account_number": "%s", "amount": "40000"}'
                % partner_bank_a.acc_number,
            }
        )

        with self.assertRaises(UserError):
            data_line._process_payment()

        self.assertEqual(data_line.state, "error")

    def _create_data_line_with_partner(self, code):
        """Create a data line linked to a payment of a named partner.

        :param code: suffix making the fixture values unique
        :return: ``customer_payment_import.data`` record
        """
        ctype = self._create_type(code="PYTT-%s" % code)
        journal = self._create_bank_journal("Test Journal %s" % code)
        partner = self.env["res.partner"].create(
            {"name": "Name Search Payer %s" % code}
        )
        payment = self.env["account.payment"].create(
            {
                "payment_type": "inbound",
                "partner_type": "customer",
                "partner_id": partner.id,
                "journal_id": journal.id,
                "amount": 1000.0,
            }
        )
        import_doc = self.env["customer_payment_import"].create(
            {
                "name": "CPI-NAME-%s" % code,
                "type_id": ctype.id,
                "journal_id": journal.id,
            }
        )
        return self.env["customer_payment_import.data"].create(
            {"import_id": import_doc.id, "sequence": 7, "payment_id": payment.id}
        )

    def _create_account_mapping(self, code):
        """Create one usage-to-account mapping line.

        :param code: suffix making the fixture values unique
        :return: ``customer_payment_import_type.account_mapping`` record
        """
        account = self.env["account.account"].create(
            {
                "name": "Mapped Receivable %s" % code,
                "code": "MAP%s" % code,
                "user_type_id": self.env.ref("account.data_account_type_receivable").id,
                "reconcile": True,
            }
        )
        usage = self.env["res_partner_bank_usage"].create(
            {"name": "Mapped Usage %s" % code, "code": "MAPU%s" % code}
        )
        ctype = self._create_type(
            code="PYTT-MAP%s" % code,
            usage_matching_method="bank_account_column",
            account_mapping_ids=[
                (0, 0, {"usage_id": usage.id, "account_id": account.id})
            ],
        )
        return ctype.account_mapping_ids

    def test_data_line_name_get(self):
        """A data line displays as ``<import name> #<sequence>``.

        Pure Python -- trigger P1 (L-01: ``action: call`` YAML discards
        the return value of ``name_get``).
        """
        line = self._create_data_line_with_partner("DGET")

        self.assertEqual(line.display_name, "CPI-NAME-DGET #7")

    def test_account_mapping_name_get(self):
        """A mapping line displays as ``<usage> - <code> <account>``.

        Pure Python -- trigger P1 (L-01: ``action: call`` YAML discards
        the return value of ``name_get``).
        """
        mapping = self._create_account_mapping("GET")

        self.assertEqual(
            mapping.display_name,
            "Mapped Usage GET - MAPGET Mapped Receivable GET",
        )

    def test_data_line_name_search(self):
        """Data lines are found by import name or partner name.

        Pure Python -- trigger P1 (L-01: ``action: call`` YAML discards
        the return value of ``name_search``).
        """
        line = self._create_data_line_with_partner("DSRC")
        obj_line = self.env["customer_payment_import.data"]

        for term in ("CPI-NAME-DSRC", "Name Search Payer DSRC"):
            found = [res[0] for res in obj_line.name_search(term)]
            self.assertIn(line.id, found)
        self.assertFalse(obj_line.name_search("no-such-data-line"))

    def test_account_mapping_name_search(self):
        """Mapping lines are found by usage name or account code.

        Pure Python -- trigger P1 (L-01: ``action: call`` YAML discards
        the return value of ``name_search``).
        """
        mapping = self._create_account_mapping("SRC")
        obj_mapping = self.env["customer_payment_import_type.account_mapping"]

        for term in ("Mapped Usage SRC", "MAPSRC"):
            found = [res[0] for res in obj_mapping.name_search(term)]
            self.assertIn(mapping.id, found)
        self.assertFalse(obj_mapping.name_search("no-such-mapping"))
