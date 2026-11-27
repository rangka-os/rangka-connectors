# Rangka Connectors

**Plug-and-play integrations for [Rangka OS](https://github.com/rangka-os/rangka-os)**, each declared in one
`connector.rk` file: how to authenticate, which events come in (webhooks, polling), which actions go out, how fields
map, and how retries and duplicates are handled. Connectors are deterministic: no LLM sits in the data path.

> **Status: v0 (October 2026).** The format and its schema are done, with WhatsApp Business as the first connector.
> The kernel runs connectors (contract 0002): webhooks at `/hooks/<org>/<connector>/<trigger>`, polls on a schedule,
> and a flow's `call` step as a queued job. Keys are set per org and never live in these files (contract 0017).

Part of the Rangka family: [rangka-os](https://github.com/rangka-os/rangka-os) ·
[rangka-apps](https://github.com/rangka-os/rangka-apps) · **rangka-connectors** ·
[rangka-ai](https://github.com/rangka-os/rangka-ai)

## Connectors

| Connector | Service | Triggers | Actions | Status |
| --- | --- | --- | --- | --- |
| [`whatsapp_business`](whatsapp_business/connector.rk) | Meta WhatsApp Cloud API | `message_received`, `message_status` (webhook, `X-Hub-Signature-256` checked) | `send_template`, `send_flow`, `send_product`, `send_product_list`; Flows and product messages, flow replies and orders arrive on `message_received` | Spec |
| [`rangka_whatsapp`](rangka_whatsapp/connector.rk) | WhatsApp from Rangka Cloud: a host connector (contract 0063 §2, `provided_by: host`), one number per business under Rangka's Meta setup, sends through Rangka Cloud's relay | `message_status`, `message_received`, `opted_out` (webhook from the host, `X-Rangka-Signature` checked with the business's own key) | `send_template` (idempotent on the document key; retried only on 429 and 5xx), `set_opt_out` | Spec (no Meta account yet; `hosts:` is a `.example` placeholder; local mock `rangka_whatsapp/mock/rangka_whatsapp_mock.py`, checked by `tests/check_rangka_whatsapp_mock.py` against the manifest; refusal codes and templates in [README](rangka_whatsapp/README.md)) |
| [`xendit`](xendit/connector.rk) | Xendit (VA, QRIS, payment links, payouts; xenPlatform sub-accounts) | `va_paid`, `qr_paid`, `invoice_paid` (webhook, `x-callback-token` checked; every callback, `paid` marks a completed payment) | `create_fixed_va`, `create_qr_code`, `create_invoice`, `get_invoice` (with retries, idempotent on the invoice number and amount); payouts v3: `create_payout`, `get_payout`, `get_balance` (idempotent on the payout number), with `payout_status` (`x-callback-token` checked) | Spec (local test-mode mock `xendit/mock/xendit_mock.py`: fixed VA and dynamic QRIS, simulated payments send the callbacks with `x-callback-token`, redelivery for idempotency tests; dummy keys only, from `XENDIT_MOCK_SECRET_KEY` and `XENDIT_MOCK_CALLBACK_TOKEN`; checked by `tests/check_xendit_mock.py`; no account used) |
| [`doku`](doku/connector.rk) | DOKU Checkout, Non-SNAP (QRIS and payment links) | `payment_notified` (webhook, DOKU's HMACSHA256 signature over Client-Id, Request-Id, Request-Timestamp, Request-Target and Digest checked by the kernel; `paid` only for status SUCCESS of a SALE or of a notification without a type; `refunded`, `refund_amount` and `refund_id` for status REFUNDED, PARTIAL_REFUNDED or VOIDED; `gateway_ref` the original request id, else the invoice number, as QRIS sends none; rules and DOKU doc links in [README](doku/README.md)) | `create_checkout` (signed with `auth.sign`, idempotent on invoice, amount and `attempt`: a new page after the old one expired is the next attempt) | Spec (needs rangka-os `auth.sign` / `verify.signature.lines`, contract 0002 refinement 11 Nov 2026; DOKU's own sample notifications and synthetic cases in `doku/fixtures`; local mock `doku/mock/doku_mock.py` (dummy keys only, from `DOKU_MOCK_SECRET_KEY`: it signs whatever it is asked), checked by `tests/check_doku_mock.py`; no account used) |
| [`doku_hosted`](doku_hosted/connector.rk) | Payments from Rangka Cloud through DOKU: a host connector (contract 0063 §2 and §5, `provided_by: host`, `money: true`), each business its own DOKU sub-merchant; actions call DOKU directly, signed like `doku` with the business's Brand ID and `shared_key` | `entry_posted` (webhook from the host, `X-Rangka-Signature` checked with the business's own key; one ledger entry: `capture`, `refund` and an estimated `fee` per capture in phase 1, signed amounts, `entry_key` for dedupe) | `create_payment` (DOKU Checkout, QRIS by default, idempotent on document, amount and `attempt`), `get_payment` (order status, a GET signed without the Digest line; a fresh ORDER_GENERATED / PENDING order is `state: pending`, never paid); no payout action and no destination field; refund, statement and balance wait for contract 0063 Open 2 | Spec (no DOKU sub-merchant yet; synthetic fixtures in `doku_hosted/fixtures`; local mock `doku_hosted/mock/doku_hosted_mock.py` for both DOKU and the host, checked by `tests/check_doku_hosted_mock.py` against the manifest; entry kinds in [README](doku_hosted/README.md)) |
| [`midtrans`](midtrans/connector.rk) | Midtrans: Snap payment page and Core API (QRIS, bank transfer virtual accounts, GoPay) | `payment_notified` (webhook, the body's `signature_key` = SHA-512 of order id, status code, gross amount and server key checked by the kernel, then confirmed with Midtrans (`confirm: get_status`) before any flow runs, because the status is not signed; every status change; `paid` only when Midtrans reports settlement, or capture with fraud status accept, for that order id and amount; `refunded` for a refund or partial refund, never money in) | `create_snap`, `charge_qris`, `charge_va`, `charge_gopay` (idempotent on invoice, amount and `attempt`; one order id per attempt: `<invoice>~<attempt>` from the second), `get_status` | Spec (needs rangka-os body-field signatures and confirmed webhooks, contract 0002 refinements 19 Nov 2026; synthetic fixtures in `midtrans/fixtures`; local mock `midtrans/mock/midtrans_mock.py` (dummy keys only, from `MIDTRANS_MOCK_SERVER_KEY`), checked by `tests/check_midtrans_mock.py`; no account used) |
| [`bca`](bca/connector.rk) | BCA SNAP API (Bank Indonesia's SNAP standard): statement and balance of one KlikBCA Bisnis account | `statement_line` (poll every 15 min of yesterday and today in WIB, or from the last poll's day after an outage, at most 7 days back; one event per line with whole-rupiah `credit`/`debit`, `occurrences` for equal lines and a `line_key`) | `bank_statement`, `balance_inquiry`; B2B token by `grant: client_credentials` with an RSA `token_sign` (contract 0084), every call HMAC-SHA512-signed by `auth.sign` over method, path, token, body hash and timestamp (contracts 0077, 0085, 0087) | Spec (no BCA account; local mock `bca/mock/bca_mock.py` checks both signatures, the token lifetime, `X-EXTERNAL-ID` and the 31-day window; checked by `tests/check_bca_mock.py` against the manifest; rules in [README](bca/README.md)) |
| [`flip`](flip/connector.rk) | Flip for Business Money Transfer: supplier and payroll payouts from the Flip deposit | `disbursement_done` (webhook, `body: form`, the validation token checked with `verify.field`; `paid_out` only for DONE, `failed` for CANCELLED, `batch_ref` from the line number) | `create_disbursement` (RSA-signed over the body, idempotency-key = the payout line, never retried by the kernel), `bank_account_inquiry`, `get_balance` (`sign: false`) | Spec (no Flip account; sandbox and production as `environments:`; local mock `flip/mock/flip_mock.py` rebuilds Flip's signature payload and sends form callbacks; `tests/check_flip_mock.py` runs a payroll batch to reconciliation; Flip's signed GETs wait on the kernel, see [README](flip/README.md)) |
| [`loyverse`](loyverse/connector.rk) | Loyverse POS API v1.0 (personal access token) | `receipt_updated`, `inventory_level_updated` (webhooks) | `list_receipts`, `list_stores`, `list_items`, `create_webhook` | Spec (fields from the public API reference, not checked against a live account) |
| [`moka`](moka/connector.rk) | Moka POS Connect API (OAuth 2.0) | `transaction_created` (poll every 5 min of the transactions Moka received in the last two days, newest first, every page through `next_url`, so late refunds and offline syncs come in again; an outlet moves from the export file to the API from its `moka_api_from` day in rangka-apps) | `latest_transactions`, `list_outlets`, `list_items` | Spec (paths to confirm once Moka approves API access; synthetic fixtures for two outlets, a refund at sale time, a refund made the next day and the per-outlet `each:` item in `moka/fixtures`) |
| [`biteship`](biteship/connector.rk) | Biteship shipping aggregator (JNE, J&T, SiCepat, AnterAja, GoSend, Grab and more) | `order_status`, `order_price`, `order_waybill` (webhooks, `x-biteship-secret` header checked, then confirmed with Biteship (`confirm: get_order`) before any flow runs, because no webhook carries our reference and the secret is one static value: `reference`, the status and the price come from Biteship's answer; `delivered`/`failed`/`on_the_way` derived from that status; the dashboard's empty test POST answered 200 by a handshake) | `search_areas`, `get_rates` and `create_order` (origin and destination by area or postal code; `create_order` idempotent on the reference), `get_order` (also the webhooks' confirm), `cancel_order`, `get_tracking` | Spec, used by rangka-apps module `shipping` (public API reference; synthetic fixtures in `biteship/fixtures`, a relabelled status and a waybill race among them, checked by `tests/check_fixtures.py`; no account used) |
| [`email`](email/connector.rk) | The business's own mailbox: IMAP or POP3 to receive, SMTP to send (domain hosting, Google Workspace and Gmail with an app password, Microsoft 365, Zoho) | `email_received` (poll every 2 min after an IMAP UID or the POP3 UIDLs seen; the first poll replays nothing; nothing is deleted on the server; attachments kept in Rangka's attachments store) | `send_email` (SMTP over TLS or STARTTLS, with retries for 4xx replies), `fetch_email` (the trigger's) | Spec (needs rangka-os contract 0068, mail connectors; synthetic fixtures in `email/fixtures`, checked by `tests/check_fixtures.py`; the kernel's own tests run it against in-process IMAP, POP3 and SMTP servers) |
| [`shopee`](shopee/connector.rk) | Shopee Open Platform, Open API v2 (one shop; the seller's own "Seller In House System" app first) | `order_changed` (poll every 10 min of the orders updated in the last two days, one detail call per order; `sold`, `shipped`, `completed`, `cancelled` derived from the status), `order_settled` (poll every hour of the escrows released in the last two days: `net`, `adjusted_net`, commission, service and transaction fees, withheld tax, the whole `order_income`), `push_received` (a hint only) | `update_stock` (absolute quantity, keyed by a required stock `revision`; per-item `failures`), `get_tracking`, `list_items`, `get_models`, and the four read by the triggers | Spec (shared mapping in [marketplace/](marketplace/README.md); the kernel cannot sign Shopee's query signature yet, so `experimental:` says what it must do and `shopee/mock/shopee_mock.py poll` signs, pages, refreshes and hands events to the flows; synthetic fixtures; checked by `tests/check_shopee_mock.py`; no account used) |
| [`tiktok_shop`](tiktok_shop/connector.rk) | TikTok Shop Partner API 202309+, which also carries Tokopedia orders (the Tokopedia Open API was shut down on 30 Sep 2025; `storefront` is the order's `commerce_platform`) | `order_changed` (poll every 10 min of the order search, paged), `order_settled` (poll every hour of the paid statements and their 202501 transactions, every page), `webhook_received` (a hint only) | `update_stock` (absolute quantity per SKU, keyed by a required stock `revision`; per-item `failures`), `get_tracking`, `list_products`, `list_shops`, and the actions read by the triggers | Spec (shared mapping in [marketplace/](marketplace/README.md); `tiktok_shop/mock/tiktok_shop_mock.py poll` signs and refreshes until the kernel can; synthetic fixtures; checked by `tests/check_tiktok_shop_mock.py`; no account used) |
| [`barcode_scanner`](barcode_scanner/connector.rk) | A barcode scanner at the outlet, run by [rangka-edge](https://github.com/rangka-os/rangka-edge) (a device connector, `via: device`, rangka-os contracts 0003 §1 and 0138; `auth: none`) | `scanner.scanned` (`code`, `symbology` when the scanner sends an AIM identifier; every scan, as a `device.read` event from the Edge) | none | Spec (needs rangka-os contract 0138 and rangka-edge#10; synthetic fixtures in `barcode_scanner/fixtures`, checked by `tests/check_fixtures.py`) |
| [`weighing_scale`](weighing_scale/connector.rk) | A weighing scale at the outlet, run by rangka-edge (a device connector, `via: device`, contracts 0003 §1 and 0138; `auth: none`) | `scale.weighed` (`mg` whole milligrams, `value` and `unit` as the scale sent them, `stable`, and the sale line it went into: `item`, `qty` in the item's selling unit, `uom`; one event per weight taken into a sale) | none | Spec (needs rangka-os contract 0138 and rangka-edge#10; synthetic fixtures in `weighing_scale/fixtures`, checked by `tests/check_fixtures.py`) |
| [`ipaymu`](ipaymu/connector.rk) | iPaymu: Take virtual account, QRIS and e-wallet payments through iPaymu. | `payment_notified` | `create_payment`, `check_transaction` | Spec (needs kernel features, see README) |
| [`duitku`](duitku/connector.rk) | Duitku: Take virtual account, QRIS and e-wallet payments through Duitku. | `payment_notified` | `create_invoice`, `get_status` | Spec (needs kernel features, see README) |
| [`tripay`](tripay/connector.rk) | TriPay (PT Trijaya Digital Grup): Take virtual account, QRIS and convenience store payments through TriPay. | `payment_status` | `create_transaction`, `get_detail` | Spec (needs kernel features, see README) |
| [`faspay`](faspay/connector.rk) | Faspay (PT Media Indonusa): Take virtual account, e-wallet and retail payments through Faspay Business. | `payment_notified` | `create_payment`, `get_status` | Spec (needs kernel features, see README) |
| [`nicepay`](nicepay/connector.rk) | NICEPAY: Take virtual account, e-wallet and QRIS payments through the NICEPAY payment page. | `payment_notified` | `create_checkout`, `get_status` | Spec (needs kernel features, see README) |
| [`espay`](espay/connector.rk) | Espay: Create virtual accounts and receive payment notifications through Espay. | `payment_notified` | `create_qris`, `create_payment_page` | Spec (create_va, get_status declare form bodies, 0083; still blocked on the computed request signature, see README) |
| [`winpay`](winpay/connector.rk) | Winpay: Create virtual accounts and receive bank payment callbacks through Winpay SNAP. | `payment_notified`, `qris_notified`, `ewallet_notified` | `create_va`, `get_status`, `create_qris`, `get_qris_status`, `create_ewallet`, `get_ewallet_status` | Spec (needs kernel features, see README) |
| [`finpay`](finpay/connector.rk) | Finpay (Finnet): Take virtual account, QRIS, e-money and card payments through the Finpay hosted payment page. | `payment_notified` | `create_payment_page`, `get_status` | Spec (needs kernel features, see README) |
| [`dana`](dana/connector.rk) | DANA Indonesia: Take DANA payments directly from DANA (Gapura hosted checkout). | `payment_notified` | `create_order`, `get_status`, `cancel_order`, `refund_order` | Spec (needs kernel features, see README) |
| [`shopeepay`](shopeepay/connector.rk) | ShopeePay Indonesia: Take ShopeePay payments directly from ShopeePay (Checkout with ShopeePay). | `payment_notified` | `create_checkout`, `get_status`, `cancel_order`, `refund_payment` | Spec (needs kernel features, see README) |
| [`ovo`](ovo/README.md) | OVO direct (Push to Pay, SNAP): partner contract; the public doc lacks paths and the HMAC encoding | none | none | Research note |
| [`gopay`](gopay/README.md) | GoPay direct: no public merchant docs; charge GoPay through `midtrans` (`charge_gopay`) | none | none | Research note |
| [`linkaja`](linkaja/README.md) | LinkAja direct: no public docs; available through Xendit, DOKU and Faspay | none | none | Research note |
| [`oy`](oy/connector.rk) | OY! Indonesia: Send money to bank accounts and e-wallets in real time through OY! Disbursement. | `disbursement_notified` | `disburse`, `get_disbursement_status`, `get_balance` | Spec (needs kernel features, see README) |
| [`midtrans_iris`](midtrans_iris/connector.rk) | Midtrans: Pay suppliers, staff and refunds to many accounts at once through Midtrans Payouts. | `payout_notified` | `create_payout`, `create_payouts`, `get_payout`, `get_balance`, `validate_account` | Spec (needs kernel features, see README) |
| [`kredivo`](kredivo/connector.rk) | Kredivo: Take Kredivo pay-later and instalment payments, and cancel or refund from Rangka. | `payment_notified` | `create_checkout`, `update_status`, `get_status`, `cancel_transaction` | Spec (needs kernel features, see README) |
| [`atome`](atome/connector.rk) | Atome: Take Atome buy-now-pay-later payments and issue refunds from Rangka. | `payment_notified` | `create_payment`, `get_payment`, `cancel_payment`, `refund_payment` | Spec |
| [`indodana`](indodana/connector.rk) | Indodana: Take Indodana Paylater instalment payments, and cancel or refund from Rangka. | `payment_notified` | `create_checkout`, `check_status`, `refund_order` | Spec (needs kernel features, see README) |
| [`akulaku`](akulaku/README.md) | Akulaku PayLater: no public merchant API docs; available through Midtrans and others | none | none | Research note |
| [`stripe`](stripe/connector.rk) | Stripe: Take international card and wallet payments through Stripe, with refunds. | `payment_event` | `get_payment_intent`, `get_event`, `create_payment_intent`, `create_refund` | Spec (create actions need the rangka-os release carrying contract 0083; Stripe-Signature check still needs the kernel, see README) |
| [`paypal`](paypal/connector.rk) | PayPal: Take international PayPal payments (order, capture) and refund them. | `payment_event` | `create_order`, `capture_order`, `get_order`, `create_refund`, `get_event` | Spec (needs kernel features, see README) |
| [`adyen`](adyen/connector.rk) | Adyen: Take payments through Adyen payment links (cards, wallets, bank transfer) and refund them. | `payment_notified` | `create_payment_link`, `get_payment_link`, `create_refund` | Spec (needs kernel features, see README) |
| [`twilio`](twilio/connector.rk) | Twilio: Send WhatsApp template and 24-hour session messages, SMS and voice calls through Twilio, receive customer messages and follow delivery. | none | `get_message`, `get_call`, `whatsapp_send_template`, `whatsapp_send_text`, `sms_send`, `voice_call` | Spec (sends need the rangka-os release carrying contract 0083; triggers wait for form webhook bodies, see README) |
| [`dialog360`](dialog360/connector.rk) | 360dialog: Send WhatsApp template and session text messages through 360dialog, receive customer messages and delivery status. | `message_event` | `send_template`, `send_text` | Spec (needs kernel features, see README) |
| [`gupshup`](gupshup/connector.rk) | Gupshup: Send WhatsApp template and session text messages through Gupshup, receive customer messages and message events. | `message_event` | `send_template`, `send_text` | Spec (sends need the rangka-os release carrying contract 0083; webhook is unverifiable, see README) |
| [`qontak`](qontak/README.md) | Qontak (Mekari) WhatsApp API: the reference is client-rendered and could not be read; hosts and SDK pointers recorded | none | none | Research note |
| [`infobip`](infobip/connector.rk) | Infobip: Send WhatsApp and SMS messages through Infobip, receive customer messages, delivery and seen reports. | `whatsapp_message_received`, `whatsapp_delivery_report`, `whatsapp_seen_report`, `sms_delivery_report` | `whatsapp_send_template`, `whatsapp_send_text`, `sms_send` | Spec (needs the rangka-os release carrying contract 0082, per-account host; webhook verification still open, see README) |
| [`wati`](wati/connector.rk) | WATI: Send WhatsApp template and session text messages through WATI, receive customer messages and message status events. | `message_event` | `send_template`, `send_session_text` | Spec (needs kernel features, see README) |
| [`damcorp`](damcorp/README.md) | Damcorp WhatsApp Business API: no public developer docs | none | none | Research note |
| [`jatis`](jatis/README.md) | Jatis Mobile WhatsApp and SMS (TD-Coster): public pages give a path and payload but no method, auth or webhook verification | none | none | Research note |
| [`fonnte`](fonnte/connector.rk) | Fonnte: Send WhatsApp text and media through the unofficial Fonnte gateway, receive incoming messages, message status and device status. | `event` | `get_device`, `send_text`, `send_media`, `send_file` | Spec (unofficial API; sends need the rangka-os release carrying contract 0083) |
| [`wablas`](wablas/connector.rk) | Wablas: Send WhatsApp text and media through the unofficial Wablas gateway, receive incoming messages, message status and device status. | `message_in`, `message_status`, `device_status` | `send_text`, `send_image`, `send_document`, `send_video`, `get_device_info` | Spec (unofficial API; needs kernel features, see README) |
| [`starsender`](starsender/connector.rk) | Starsender: Send WhatsApp text and media through the unofficial Starsender gateway, receive incoming messages and read device status. | `message_in` | `send_text`, `send_media`, `get_message`, `get_device`, `list_devices` | Spec (unofficial API; needs kernel features, see README) |
| [`watzap`](watzap/connector.rk) | WatZap: Spec for WatZap unofficial API numbers (text, images, files); not runnable until the kernel allows a secret in a request body. | none | none | Spec (unofficial API; needs kernel features, see README) |
| [`woowa`](woowa/README.md) | Woowa unofficial WhatsApp gateway: the API reference at api.woo-wa.com is an empty viewer | none | none | Research note |
| [`waha`](waha/connector.rk) | WAHA (devlikeapro): WhatsApp through your own WAHA server (unofficial): send text, images, files, receive messages, acks and session status. | `waha_event` | `send_text`, `send_image`, `send_file`, `get_session` | Spec (unofficial API; needs kernel features, see README) |
| [`evolution_api`](evolution_api/connector.rk) | Evolution Foundation: WhatsApp through your own Evolution API server (unofficial): send text and media, receive messages, message status, connection state. | `evolution_event` | `send_text`, `send_media`, `get_connection_state` | Spec (unofficial API; needs kernel features, see README) |
| [`pajakio`](pajakio/connector.rk) | Pajak.io: Create output tax invoices and check withholding slip status through the Pajak.io host-to-host API. | none | `create_vat_output`, `list_vat_outputs`, `get_vat_output`, `get_vat_output_pdf`, `update_vat_output`, `cancel_vat_output`, `delete_vat_output`, `get_bupot_status` | Spec |
| [`onlinepajak`](onlinepajak/README.md) | OnlinePajak e-Faktur/e-Bupot (PJAP): developer portal unreachable on 26 Nov 2026; re-check before planning | none | none | Research note |
| [`klikpajak`](klikpajak/README.md) | Mekari Klikpajak e-Faktur (PJAP): Mekari developer portal appears to hold docs, in maintenance on 26 Nov 2026 | none | none | Research note |
| [`pajakku`](pajakku/README.md) | Pajakku e-Faktur/e-Bupot (PJAP): partner API by agreement, no public docs | none | none | Research note |
| [`coretax`](coretax/README.md) | Coretax DJP host-to-host: only through a PJAP (PER-5/PJ/2025); Rangka exports Coretax XML today | none | none | Research note |
| [`vida`](vida/connector.rk) | VIDA: Send PDFs for digital signature and e-Meterai through VIDA. | `event` | `start_signature`, `get_status`, `download_signed`, `vsp_emeterai_quota`, `vsp_emeterai_doc_types`, `verify_identity`, `get_kyc_status`, `emeterai_quota`, `emeterai_doc_types`, `emeterai_upload`, `emeterai_status` | Spec (upload_document, create_envelope declare multipart, 0083; still blocked on the client_credentials token, see README) |
| [`privy`](privy/connector.rk) | PrivyID: Verify identity (NIK and selfie) through PrivyID. | none | `verify_user`, `create_session`, `exchange_code` | Spec (needs kernel features, see README) |
| [`mekari_sign`](mekari_sign/connector.rk) | Mekari: Send documents for e-signature, e-Meterai and e-KYC through Mekari Sign. | `document_event`, `kyc_event` | `request_sign`, `stamp_emeterai`, `get_document`, `download_document`, `void_document`, `resend_document`, `ekyc_invite` | Spec (needs the rangka-os release with contracts 0077 and 0085; callback key check experimental, see README) |
| [`docusign`](docusign/connector.rk) | DocuSign: Send documents for signature, track their status and download the signed result through DocuSign. | `envelope_event` | `create_envelope`, `get_envelope`, `download_document` | Spec |
| [`verihubs`](verihubs/connector.rk) | Verihubs: Check a NIK, compare a face with the ID card and test liveness through Verihubs. | none | `verify_nik`, `compare_faces`, `check_liveness` | Spec |
| [`peruri`](peruri/README.md) | Peruri e-Meterai and Peruri Sign: API docs unconfirmed; distributor route (VIDA, Mekari Sign) documented | none | none | Research note |
| [`satusehat`](satusehat/connector.rk) | Kementerian Kesehatan RI: Look up SATUSEHAT patient and practitioner numbers from the NIK, and send visits (Encounter) and vital signs (Observation) to Kemenkes. | none | `find_patient_by_nik`, `find_practitioner_by_nik`, `create_encounter`, `create_observation`, `get_organization`, `get_location` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants), see README) |
| [`bpjs_kesehatan`](bpjs_kesehatan/connector.rk) | BPJS Kesehatan: Check BPJS Kesehatan membership and referrals through the VClaim web service. | none | `vclaim_peserta_by_noka`, `vclaim_peserta_by_nik`, `vclaim_rujukan_by_nomor` | Spec (needs kernel features, see README) |
| [`oss`](oss/README.md) | OSS RBA (NIB lookup): no public API for businesses | none | none | Research note |
| [`ceisa`](ceisa/README.md) | CEISA 4.0 (Bea Cukai) host-to-host: auth, headers and dev host recorded; token flow and payloads still to read | none | none | Research note |
| [`lkpp`](lkpp/README.md) | LKPP e-Katalog and SPSE/INAPROC: no public seller API | none | none | Research note |
| [`bpjs_ketenagakerjaan`](bpjs_ketenagakerjaan/README.md) | BPJS Ketenagakerjaan SIPP: Excel template upload; columns to take from the real template (payroll module) | none | none | Research note |
| [`gmail`](gmail/connector.rk) | Google: Send mail, search and read messages, and pick up new mail through a Gmail or Google Workspace account. | `message_received` | `send_message`, `list_messages`, `get_message`, `list_history`, `get_profile` | Spec (needs kernel features, see README) |
| [`google_contacts`](google_contacts/connector.rk) | Google: List, search, create and update Google Contacts, and pick up changed contacts. | `contact_changed` | `list_connections`, `search_contacts`, `create_contact`, `update_contact` | Spec (needs kernel features, see README) |
| [`google_calendar`](google_calendar/connector.rk) | Google: Sync appointments, rentals and classes with Google Calendar, with a Google Meet link. | `event_changed` | `list_calendars`, `create_event`, `create_event_with_meet`, `update_event`, `delete_event`, `list_events`, `poll_events`, `query_free_busy` | Spec (needs kernel features, see README) |
| [`google_drive`](google_drive/connector.rk) | Google: Create folders, upload files, list a folder, share files and watch changes in Google Drive. | `files_modified` | `create_folder`, `create_file`, `upload_file`, `update_file_metadata`, `list_files`, `get_file`, `share_file`, `list_modified`, `get_start_page_token`, `list_changes`, `watch_changes`, `stop_channel` | Spec (upload_file needs the rangka-os release carrying contract 0083) |
| [`google_sheets`](google_sheets/connector.rk) | Google: Append rows, read and update ranges, add tabs and create spreadsheets in Google Sheets. | none | `get_values`, `append_values`, `update_values`, `add_sheet`, `create_spreadsheet` | Spec |
| [`google_business_profile`](google_business_profile/connector.rk) | Google: Read Google reviews, reply to them and change a location's opening hours. | `review_received` | `list_accounts`, `list_locations`, `list_reviews`, `reply_review`, `update_hours` | Spec (needs kernel features, see README) |
| [`google_places`](google_places/connector.rk) | Google: Search addresses and places on Google Maps. Paid alternative to the built-in maps. | none | `autocomplete`, `get_place`, `search_text`, `geocode`, `reverse_geocode` | Spec |
| [`google_ads`](google_ads/connector.rk) | Google: Send offline conversions to Google Ads and receive leads from ad lead forms. | `lead_form` | `upload_click_conversion` | Spec (needs kernel features, see README) |
| [`google_data_manager`](google_data_manager/connector.rk) | Google: Send offline conversions to Google Ads through the Data Manager API. | none | `ingest_conversion` | Spec |
| [`google_analytics`](google_analytics/connector.rk) | Google: Send server-side purchase and lead events to Google Analytics 4. | none | `send_event`, `send_purchase`, `send_lead`, `validate_event` | Spec |
| [`bigquery`](bigquery/connector.rk) | Google: Stream Rangka data into BigQuery and read it back with SQL. | none | `insert_rows`, `run_query`, `get_query_results` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants), see README) |
| [`google_chat`](google_chat/connector.rk) | Google: Post messages and cards to a Google Chat space through an incoming webhook, including thread replies. | none | `post_message`, `post_card` | Spec (needs kernel features, see README) |
| [`google_document_ai`](google_document_ai/connector.rk) | Google Cloud: Read invoices and receipts with Document AI to pre-fill a draft bill or claim a person checks. | none | `process_invoice`, `process_expense` | Spec |
| [`shipper`](shipper/connector.rk) | Shipper: Ship through many couriers and instant carriers with Shipper: rates, COD, status tracking and cancellation. | `order_status` | `search_locations`, `get_rates`, `create_order`, `request_pickup`, `get_order`, `get_order_by_reference`, `cancel_order` | Spec (needs kernel features, see README) |
| [`kiriminaja`](kiriminaja/connector.rk) | KiriminAja: Ship through many express couriers with KiriminAja, with rates, COD, pickup schedules and tracking. | `shipment_event` | `search_areas`, `get_rates`, `get_schedules`, `create_order`, `get_tracking`, `cancel_order`, `set_callback` | Spec |
| [`everpro`](everpro/connector.rk) | Everpro: Ship through many couriers with Everpro, with rates, COD, AWB numbers and tracking. | `tracking_updated`, `awb_assigned`, `last_mile` | `search_locations`, `get_rates`, `create_order`, `request_awb`, `get_awb`, `get_order`, `get_tracking`, `cancel_order` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants), see README) |
| [`anteraja`](anteraja/connector.rk) | AnterAja: Ship with AnterAja through the partner API: rates, create the airway bill and pickup, cancel, tracking, status push. | `anteraja_status` | `get_rates`, `create_order`, `cancel_order`, `get_tracking` | Spec (needs kernel features, see README) |
| [`jne`](jne/README.md) | JNE: partner API by contract, no public docs; available through biteship | none | none | Research note |
| [`jnt`](jnt/README.md) | J&T Express: public portal documents fields, but endpoint URLs are dashboard-only and the MD5 signature is not expressible; available through biteship | none | none | Research note |
| [`sicepat`](sicepat/README.md) | SiCepat: partner API by contract, no public docs; available through biteship | none | none | Research note |
| [`ninja_xpress`](ninja_xpress/connector.rk) | Ninja Xpress (Ninja Van): Ship with Ninja Xpress (Ninja Van Indonesia): price estimate, create and cancel orders, and parcel status updates. | `order_status` | `get_rates`, `create_order`, `cancel_order` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants), see README) |
| [`lion_parcel`](lion_parcel/connector.rk) | Lion Parcel: Ship with Lion Parcel: corporate rates, booking (STT), tracking and status updates. | `status_updated` | `get_rates`, `create_booking`, `get_tracking` | Spec (needs kernel features, see README) |
| [`pos_indonesia`](pos_indonesia/README.md) | Pos Indonesia: corporate partner API, no public docs; available through biteship | none | none | Research note |
| [`id_express`](id_express/README.md) | ID Express: no official public API docs; available through biteship | none | none | Research note |
| [`gosend`](gosend/README.md) | GoSend: partner-only API under NDA; available through biteship | none | none | Research note |
| [`grabexpress`](grabexpress/connector.rk) | Grab: Send parcels instantly or same day with Grab drivers, with quotes, cancel and tracking. | `delivery_status` | `get_quotes`, `create_delivery`, `get_delivery`, `cancel_delivery` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants), see README) |
| [`lalamove`](lalamove/connector.rk) | Lalamove: Book Lalamove instant couriers (motorbike or van), get prices, cancel and follow the driver. | `order_event` | `get_cities`, `get_quotation`, `place_order`, `get_order`, `get_driver`, `cancel_order` | Spec (needs kernel features, see README) |
| [`paxel`](paxel/connector.rk) | Paxel: Ship parcels same day or next day with Paxel couriers, with rates, tracking and cancel. | `shipment_status` | `get_rate`, `create_shipment`, `track_shipment`, `get_shipments_by_date`, `cancel_shipment` | Spec (needs kernel features, see README) |
| [`zenziva`](zenziva/connector.rk) | Zenziva: Send masked SMS, SMS OTP and voice calls through Zenziva, check the balance, and receive WhatsApp delivery status. | `wa_status` | `get_balance` | Spec (needs kernel features, see README) |
| [`citcall`](citcall/connector.rk) | Citcall: Send missed-call OTP, SMS and SMS OTP through Citcall and receive delivery reports. | `delivery_report` | `send_miscall_otp`, `send_sms`, `send_sms_otp` | Spec (needs kernel features, see README) |
| [`vonage`](vonage/connector.rk) | Vonage: Send SMS and OTP (Verify) through Vonage, check the balance, and receive SMS delivery receipts. | `delivery_receipt` | `get_balance`, `send_sms`, `send_otp`, `check_otp` | Spec (sends need the rangka-os release carrying contract 0083; receipt is unverifiable, see README) |
| [`telegram`](telegram/connector.rk) | Telegram: Receive messages and button presses of a Telegram bot through a webhook. | `update_received` | none | Spec (needs kernel features, see README) |
| [`line`](line/connector.rk) | LY Corporation (LINE): Send LINE push, reply and multicast messages and receive customer messages through the Messaging API. | `event_received` | `push_message`, `reply_message`, `multicast_message`, `get_profile` | Spec |
| [`meta_messaging`](meta_messaging/connector.rk) | Meta Messenger Platform and Instagram Messaging API: Receive and answer Messenger and Instagram direct messages from one Meta webhook. | `message_received` | `messenger_send_text`, `messenger_send_attachment`, `instagram_send_text`, `instagram_send_attachment` | Spec |
| [`snap_bi`](snap_bi/README.md) | SNAP BI (Bank Indonesia/ASPI open-API standard): the shared reference for every bank connector, and the kernel signing it needs | none | none | Standard note |
| [`bca`](bca/connector.rk) | Bank Central Asia: Balance, account statement and Virtual Account status through BCA's SNAP API. | `va_payment_notified` | `balance_inquiry`, `bank_statement`, `va_status`, `account_inquiry_internal`, `transfer_intrabank`, `transfer_interbank`, `transfer_status` | Spec (needs kernel features, see README) |
| [`bni`](bni/connector.rk) | PT Bank Negara Indonesia (Persero) Tbk: Balance, account check, BNI and interbank transfer, and transfer status through BNI SNAP BI. | none | `balance_inquiry`, `account_inquiry_internal`, `account_inquiry_external`, `transfer_intrabank`, `transfer_interbank`, `transfer_status` | Spec (needs kernel features, see README) |
| [`bri`](bri/connector.rk) | PT Bank Rakyat Indonesia (Persero) Tbk: Balance, account check and BRI-to-BRI transfer through BRIAPI SNAP BI. | none | `balance_inquiry`, `account_inquiry_internal`, `transfer_intrabank` | Spec (needs kernel features, see README) |
| [`brick`](brick/connector.rk) | Brick: Send payouts from the Brick balance, read the ledger and balance, and extract bank statement PDFs. | `disbursement_status` | `create_disbursement`, `get_disbursement`, `get_disbursement_by_reference`, `get_ledger`, `get_balance`, `get_topup_history`, `extract_bank_statement` | Spec (needs kernel features, see README) |
| [`ayoconnect`](ayoconnect/connector.rk) | Ayoconnect: Send instant bank transfers and read the balance and status through Ayoconnect Instant Transfer. | `disbursement_status` | `get_balance`, `create_disbursement`, `check_disbursement` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants); the per-call A-Correlation-ID is still a kernel need, see README) |
| [`brankas`](brankas/connector.rk) | Brankas: Pay out from a corporate bank account through Brankas Disburse, with bank accounts, beneficiary banks and status. | `disbursement_callback` | `create_disbursement`, `get_disbursements`, `get_bank_accounts`, `get_beneficiary_banks`, `account_inquiry`, `get_callback_urls`, `upsert_callback_url`, `get_notification_setting` | Spec (needs kernel features, see README) |
| [`mandiri`](mandiri/README.md) | Bank Mandiri SNAP: portal is JS/login-gated, no readable reference | none | none | Research note |
| [`cimb_niaga`](cimb_niaga/README.md) | CIMB Niaga SNAP: product titles public, API reference behind login | none | none | Research note |
| [`permata`](permata/README.md) | PermataBank: no developer portal we could open | none | none | Research note |
| [`bsi`](bsi/README.md) | BSI (Bank Syariah Indonesia): no public developer docs; SNAP vs proprietary unconfirmed | none | none | Research note |
| [`bank_jago`](bank_jago/README.md) | Bank Jago: partner-only API, no public reference | none | none | Research note |
| [`amazon_ses`](amazon_ses/connector.rk) | Amazon Web Services: Send email through the Amazon SES v2 API (SigV4 through `auth.sign`; the SNS events trigger stays experimental, SES SMTP works through the email connector). | none | `send_email_text`, `send_email_html` (need the rangka-os release carrying contract 0077) | Spec (synthetic fixture in `amazon_ses/fixtures`; needs contract 0077) |
| [`mailgun`](mailgun/connector.rk) | Mailgun: Send email through Mailgun and follow delivered, bounced, complaint and open events. | `email_event` | none | Spec (needs kernel features, see README) |
| [`sendgrid`](sendgrid/connector.rk) | Twilio SendGrid: Send email through SendGrid; delivery, bounce, complaint and open events and inbound email need kernel support first. | none | `send_email` | Spec (needs kernel features, see README) |
| [`postmark`](postmark/connector.rk) | Postmark: Send transactional email through Postmark, follow delivered, bounced, complaint, open and click events, and receive inbound email. | `email_event`, `email_received` | `send_email`, `send_template_email` | Spec |
| [`brevo`](brevo/connector.rk) | Brevo: Send transactional email through Brevo, follow delivered, bounced, complaint, open and click events, and receive inbound email. | `email_event`, `email_received` | `send_email`, `send_template_email` | Spec |
| [`resend`](resend/connector.rk) | Resend: Send transactional email through Resend, follow delivered, bounced, complaint, open and click events, and receive inbound email. | `email_event` | `send_email`, `send_template_email`, `get_received_email` | Spec (needs kernel features, see README) |
| [`mailchimp`](mailchimp/connector.rk) | Mailchimp (Intuit): Add or update contacts in a Mailchimp audience (merge fields and tags), unsubscribe, send campaigns. | none | `audiences_list`, `member_upsert`, `member_get`, `member_unsubscribe`, `member_archive`, `campaign_send`, `automation_start` | Spec (needs kernel features, see README) |
| [`kirim_email`](kirim_email/connector.rk) | Kirim.Email: Add, read and remove subscribers in Kirim.Email lists (tags and custom fields). | none | `lists_get`, `subscriber_get` | Spec (subscriber_add declares a form body, 0083; still blocked on the per-request Auth-Token, see README) |
| [`mailketing`](mailketing/connector.rk) | Mailketing: Add subscribers to Mailketing lists, send email, receive subscribe, unsubscribe and bounce webhooks. | `subscriber_added`, `subscriber_unsubscribed`, `email_bounced` | `lists_get`, `subscriber_add`, `send_email` | Spec (needs kernel features, see README) |
| [`outlook`](outlook/connector.rk) | Microsoft: Send and read Outlook mail and manage the calendar through Microsoft Graph, with Teams meeting links. | `new_mail`, `event_changed` | `send_mail`, `list_messages`, `get_message`, `poll_inbox`, `create_event`, `create_event_with_teams`, `update_event`, `delete_event`, `list_calendar_view`, `poll_calendar` | Spec (needs kernel features, see README) |
| [`onedrive`](onedrive/connector.rk) | Microsoft: Create folders, list a folder, create sharing links and watch file changes in OneDrive and SharePoint document libraries. | `item_changed` | `create_folder`, `list_children`, `get_item`, `create_link`, `list_changes`, `poll_changes` | Spec (needs kernel features, see README) |
| [`excel_online`](excel_online/connector.rk) | Microsoft: Read and write cell ranges, add table rows and list worksheets in Excel workbooks on OneDrive or SharePoint. | none | `list_worksheets`, `get_range`, `update_range`, `add_table_rows`, `create_session` | Spec |
| [`microsoft_teams`](microsoft_teams/connector.rk) | Microsoft: Post to a Microsoft Teams channel or chat through Microsoft Graph, reply to a message, and look up team, channel and chat ids. | none | `post_channel_message`, `reply_to_channel_message`, `post_chat_message`, `list_joined_teams`, `list_channels`, `list_chats` | Spec (needs kernel features, see README) |
| [`power_bi`](power_bi/connector.rk) | Microsoft: Push business data into Power BI: create push datasets, add and clear rows, and push to a streaming dataset. | none | `list_datasets`, `list_datasets_in_group`, `create_push_dataset`, `create_push_dataset_in_group`, `add_rows`, `add_rows_in_group`, `clear_rows`, `clear_rows_in_group`, `stream_rows` | Spec (needs kernel features, see README) |
| [`azure_blob`](azure_blob/connector.rk) | Microsoft: Store and read JSON documents in the company's Azure Blob Storage container. | none | `put_json_blob`, `get_json_blob` | Spec (needs the rangka-os release carrying contract 0082, per-account host; JSON blobs only, files, XML listing, Shared Key and SAS stay blocked, see README) |
| [`azure_document_intelligence`](azure_document_intelligence/connector.rk) | Microsoft: Read invoices and receipts with Azure Document Intelligence to pre-fill a draft bill or claim a person checks. | none | none | Spec (needs kernel features, see README) |
| [`dynamics_365`](dynamics_365/connector.rk) | Microsoft: Sync customers and leads from the outlet to Dynamics 365 / Dataverse, upsert accounts and contacts, create leads, read changes. | `account_changed`, `contact_changed`, `lead_changed` | `upsert_account`, `upsert_contact`, `create_lead`, `list_accounts`, `list_contacts`, `list_leads` | Spec (needs the rangka-os release carrying contract 0082, per-account host; delta tracking and client credentials stay experimental, see README) |
| [`business_central`](business_central/connector.rk) | Microsoft: Send outlet sales, customers, items and journals to head-office Business Central, and read changes back. | `customer_changed`, `item_changed`, `sales_invoice_changed` | `list_companies`, `list_customers`, `create_customer`, `list_items`, `create_item`, `list_vendors`, `create_vendor`, `list_sales_invoices`, `create_sales_invoice`, `get_sales_invoice`, `post_sales_invoice`, `create_purchase_invoice`, `list_journals`, `create_journal_line`, `post_journal` | Spec (needs kernel features, see README) |
| [`lazada`](lazada/connector.rk) | Lazada: Pull Lazada orders and fee lines, push stock to Lazada. | `order_changed`, `order_settled` | `list_orders`, `get_order_detail`, `list_settlements`, `get_settlement`, `get_tracking` | Spec (needs kernel features, see README) |
| [`shopify`](shopify/connector.rk) | Shopify: Read Shopify orders, push stock, manage products, receive order and stock webhooks. | `order_event`, `product_event`, `inventory_level_changed` | `get_order`, `list_orders`, `find_inventory_item`, `inventory_set`, `list_products`, `create_product`, `update_product`, `update_variant`, `subscribe_webhook` | Spec (needs the rangka-os release carrying contract 0082, per-account host; the client-credentials token grant stays experimental, see README) |
| [`woocommerce`](woocommerce/connector.rk) | WooCommerce: Read WooCommerce orders, update order status, manage products, push stock, receive order and product webhooks. | `order_event`, `product_event` | `get_order`, `list_orders`, `update_order_status`, `list_products`, `create_product`, `update_product`, `set_stock`, `set_variation_stock` | Spec (needs the rangka-os release carrying contract 0082, owner-domain host with a risk warning; keys stay in the query until Basic with a password, see README) |
| [`ginee`](ginee/connector.rk) | Ginee: Pull orders from every marketplace linked in Ginee and push stock to Ginee. | `ginee_pushed`, `order_changed` | `list_orders`, `get_orders`, `update_stock`, `get_tracking` | Spec (needs kernel features, see README) |
| [`jubelio`](jubelio/connector.rk) | Jubelio: Pull orders from every marketplace linked in Jubelio. | `salesorder_pushed`, `order_changed` | `list_orders`, `get_order`, `get_tracking` | Spec (needs kernel features, see README) |
| [`meta_commerce`](meta_commerce/connector.rk) | Meta: Sync items to a Meta catalogue, send Purchase/Lead conversions to the Conversions API and receive Lead Ads leads. | `lead_received` | `upsert_item`, `batch_items`, `check_batch`, `send_event`, `get_lead` | Spec |
| [`tiktok_ads`](tiktok_ads/connector.rk) | TikTok for Business: Send Purchase or Lead conversions to the TikTok Events API so TikTok ads can be measured. | none | `send_event` | Spec |
| [`grabfood`](grabfood/connector.rk) | Grab: Take GrabFood orders into the cashier, accept or reject, mark ready, pause the store and mark items sold out. | `order_changed`, `order_submitted`, `order_state` | `list_orders`, `get_order`, `accept_order`, `reject_order`, `mark_order_ready`, `get_store_status`, `pause_store`, `set_item_availability` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants); Grab's partner token endpoint stays experimental, see README) |
| [`gofood`](gofood/connector.rk) | Gojek (GoBiz): Take GoFood orders into the cashier, accept or reject, mark food ready and mark menu items sold out. | `gofood_event` | `accept_order`, `reject_order`, `mark_food_ready`, `set_item_stock`, `set_variant_stock`, `update_catalog` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants); outlet open/close stays experimental, see README) |
| [`siteminder`](siteminder/connector.rk) | SiteMinder: SiteMinder hotel channel manager (pmsXchange): list room and rate plan codes and trigger the reservation import. | none | `get_room_rates`, `import_reservations` | Spec (needs kernel features, see README) |
| [`blibli`](blibli/README.md) | Blibli marketplace: Seller API issued to sellers privately, no public reference | none | none | Research note |
| [`zalora`](zalora/README.md) | Zalora Seller Center: public OAuth client-credentials page; order and product references need a login | none | none | Research note |
| [`sirclo`](sirclo/README.md) | SIRCLO: storefront GraphQL only, no public seller API | none | none | Research note |
| [`shopeefood`](shopeefood/README.md) | ShopeeFood: partner integration under NDA, no public docs | none | none | Research note |
| [`traveloka`](traveloka/README.md) | Traveloka hotel connectivity: NDA and certification, OTA XML | none | none | Research note |
| [`tiket_com`](tiket_com/README.md) | tiket.com: public affiliate (demand-side) and corporate APIs; no public supply-side spec | none | none | Research note |
| [`pawoon`](pawoon/connector.rk) | Pawoon: Pull transactions, outlets and products from Pawoon POS. | `transaction_created` | `latest_transactions`, `list_transaction_items`, `list_outlets`, `list_items` | Spec (needs the rangka-os release carrying contract 0084 (OAuth2 grants), see README) |
| [`iseller`](iseller/connector.rk) | iSeller: BLOCKED until the kernel supports a per-store host: iSeller POS outlets, products, stock. | none | `list_outlets`, `get_product`, `list_outlet_stock` | Spec (needs kernel features, see README) |
| [`olsera`](olsera/connector.rk) | Olsera: Read stores, products and orders from Olsera POS and get order status changes. | `status_changed` | `list_stores`, `get_store`, `list_products`, `get_product`, `list_closed_orders`, `get_closed_order`, `list_cancelled_orders`, `list_sales_returns` | Spec (needs kernel features, see README) |
| [`majoo`](majoo/README.md) | majoo Open API: paid (Rp25M first year, Rp12M a year after), documents only after approval | none | none | Research note |
| [`qasir`](qasir/README.md) | Qasir: no public API; use the pos_sales_file import | none | none | Research note |
| [`accurate`](accurate/connector.rk) | CPS Software (Accurate Online): Push journal vouchers, customers, vendors and items to Accurate Online and read the chart of accounts. | none | `db_list`, `open_db`, `list_accounts`, `save_journal_voucher`, `get_journal_voucher`, `save_customer`, `save_vendor`, `save_item` | Spec (needs kernel features, see README) |
| [`xero`](xero/connector.rk) | Xero: Push manual journals, sales invoices and bills, contacts and items to Xero; pull the chart of accounts and tax rates. | `xero_event` | `create_manual_journal`, `get_manual_journal`, `create_invoice`, `get_invoice`, `upsert_contact`, `list_contacts`, `upsert_item`, `list_accounts`, `list_tax_rates` | Spec (needs kernel features, see README) |
| [`quickbooks`](quickbooks/connector.rk) | Intuit: Push journal entries, invoices, bills, customers, vendors and items to QuickBooks Online; pull accounts and tax codes. | `qbo_event`, `invoice_changed`, `bill_changed`, `customer_changed` | `cdc_changes`, `create_journal_entry`, `create_invoice`, `get_invoice`, `create_bill`, `upsert_customer`, `upsert_vendor`, `upsert_item`, `list_accounts`, `list_tax_codes`, `list_tax_rates` | Spec (needs kernel features, see README) |
| [`sap_s4hana`](sap_s4hana/connector.rk) | SAP: Read business partners and journal entry items in head-office SAP S/4HANA Cloud. Journal posting is SOAP and not supported yet. | none | `list_business_partners`, `list_journal_entry_items` | Spec (needs the rangka-os release carrying contract 0082, per-account host; writes need CSRF and SOAP/XML, see README) |
| [`netsuite`](netsuite/connector.rk) | Oracle: Send outlet daily journals, invoices and customers to head-office NetSuite and read with SuiteQL. | none | `suiteql_query`, `upsert_customer`, `upsert_journal_entry`, `upsert_invoice` | Spec (needs the rangka-os release carrying contract 0082, per-account host; token refresh and TBA/JWT auth still blocked, see README) |
| [`sap_business_one`](sap_business_one/connector.rk) | SAP: Send outlet daily journals and invoices to SAP Business One (Service Layer), pull items and business partners. Experimental, cannot run yet. | none | none | Spec (needs kernel features, see README) |
| [`jurnal`](jurnal/README.md) | Mekari Jurnal: portal in maintenance (26 Nov 2026); OAuth2 vs HMAC to settle before a spec | none | none | Research note |
| [`zahir`](zahir/README.md) | Zahir Online: API page renders empty; docs on request | none | none | Research note |
| [`hubspot`](hubspot/connector.rk) | HubSpot: Sync HubSpot contacts, companies and deals with Rangka leads and deals. | `contact_modified`, `company_modified`, `deal_modified` | `upsert_objects`, `search_objects`, `search_modified`, `get_object`, `associate_objects` | Spec (needs kernel features, see README) |
| [`salesforce`](salesforce/connector.rk) | Salesforce: Sync Salesforce leads, contacts and opportunities with Rangka leads and deals. | `lead_modified`, `contact_modified`, `opportunity_modified` | `upsert_record`, `soql_query`, `soql_query_more`, `get_record` | Spec (needs the rangka-os release carrying contract 0082, per-account host; Outbound Messages (SOAP) stay experimental, see README) |
| [`zoho_crm`](zoho_crm/connector.rk) | Zoho: Sync Zoho CRM leads, contacts and deals with Rangka leads and deals. | `lead_modified`, `contact_modified`, `deal_modified` | `upsert_records`, `coql_query`, `get_record` | Spec (needs kernel features, see README) |
| [`qontak_crm`](qontak_crm/connector.rk) | Mekari: Sync Qontak CRM contacts, deals and tasks with Rangka leads and deals (waiting for Mekari HMAC signing in the kernel). | none | `list_contacts`, `create_contact`, `update_contact`, `list_deals`, `get_deal`, `create_deal`, `update_deal`, `list_pipelines`, `list_stages`, `list_tasks`, `create_task` | Spec (needs kernel features, see README) |
| [`zendesk`](zendesk/connector.rk) | Zendesk: Open tickets from an invoice or order, reply, read status and watch ticket changes in Zendesk. | `ticket_changed` | `create_ticket`, `get_ticket`, `add_comment`, `list_changed_tickets` | Spec (needs the rangka-os release carrying contract 0082, per-account host; webhook signature stays experimental, see README) |
| [`freshdesk`](freshdesk/connector.rk) | Freshworks: Open tickets from an invoice, reply, add notes, read status, get updates in Freshdesk. | `ticket_event` | `create_ticket`, `get_ticket`, `reply_ticket`, `add_note` | Spec (needs the rangka-os release carrying contract 0082, per-account host; see README) |
| [`intercom`](intercom/connector.rk) | Intercom: Open tickets from an invoice or order, reply or add a note, read status and receive ticket updates in Intercom. | `ticket_event` | `create_ticket`, `get_ticket`, `reply_ticket` | Spec |
| [`calendly`](calendly/connector.rk) | Calendly: Turn Calendly bookings into appointments and follow cancellations. | `booking_notified` | `get_current_user`, `list_events`, `get_event`, `get_invitee`, `list_invitees`, `cancel_event`, `create_webhook_subscription`, `list_webhook_subscriptions` | Spec (needs kernel features, see README) |
| [`cal_com`](cal_com/connector.rk) | Cal.com: Turn Cal.com bookings into appointments and follow cancellations and reschedules. | `booking_notified` | `list_bookings`, `get_booking`, `cancel_booking`, `reschedule_booking` | Spec (needs kernel features, see README) |
| [`talenta`](talenta/connector.rk) | Mekari: Import employees, pull attendance, time off and payroll totals from Mekari Talenta (waiting for HMAC signing in the kernel). | none | `list_employees`, `get_employee`, `create_employee`, `list_attendance_activities`, `list_time_off`, `get_payroll_report`, `list_payslips`, `get_payroll_info` | Spec (clock_event declares multipart, 0083; still blocked on Mekari HMAC signing, see README) |
| [`gadjian`](gadjian/connector.rk) | Gadjian (API host unconfirmed): Pull employees, payroll slips (income and deduction components) and attendance from Gadjian through the Open API v2. | none | `list_employees`, `propose_employee_update`, `list_payrolls`, `get_payroll`, `add_income`, `update_income`, `delete_income`, `add_deduction`, `update_deduction`, `delete_deduction`, `list_attendances`, `get_attendance`, `set_attendance` | Spec (needs kernel features, see README) |
| [`linovhr`](linovhr/README.md) | LinovHR (research note) | none | none | Research note |
| [`jobstreet`](jobstreet/README.md) | JobStreet (SEEK API) (research note) | none | none | Research note |
| [`glints`](glints/README.md) | Glints (research note) | none | none | Research note |
| [`kalibrr`](kalibrr/README.md) | Kalibrr (research note) | none | none | Research note |
| [`linkedin_jobs`](linkedin_jobs/README.md) | LinkedIn Jobs (Job Posting API, Apply Connect) (research note) | none | none | Research note |
| [`snowflake`](snowflake/connector.rk) | Snowflake: Export Rangka data into Snowflake for BI and run read queries through the SQL API. | none | `run_statement`, `get_statement`, `cancel_statement` | Spec (needs kernel features, see README) |
| [`redshift`](redshift/connector.rk) | Amazon Web Services: Export Rangka data into Redshift and run queries through the Data API (SigV4 signing in, actions wait for the JSON 1.1 Content-Type). | none | none | Spec (needs kernel features, see README) |
| [`clickhouse`](clickhouse/connector.rk) | ClickHouse: Export Rangka data into ClickHouse for BI and run read queries over HTTP. | none | `run_query`, `insert_row` | Spec (needs kernel features, see README) |
| [`dropbox`](dropbox/connector.rk) | Dropbox: Create folders, upload files, list a folder, create share links and watch a drop folder for new files in Dropbox. | `file_listed` | `create_folder`, `upload`, `list_folder`, `list_folder_continue`, `get_latest_cursor`, `get_metadata`, `create_shared_link`, `list_shared_links`, `list_watch_folder` | Spec (upload needs the rangka-os release carrying contract 0083) |
| [`box`](box/connector.rk) | Box: Create folders, upload files, list a folder, create shared links and watch file events in Box. | `event_occurred` | `create_folder`, `upload_file`, `list_items`, `get_file`, `create_shared_link`, `list_events` | Spec (upload_file needs the rangka-os release carrying contract 0083) |
| [`google_cloud_storage`](google_cloud_storage/connector.rk) | Google: Store JSON documents and files, list a bucket and watch for new objects in Google Cloud Storage. | `object_listed` | `list_objects`, `get_object`, `put_json_object`, `upload_object`, `list_watch_objects` | Spec (upload_object needs the rangka-os release carrying contract 0083) |

Specs with a `fixtures/` folder are checked without network or account: `python3 tests/check_fixtures.py` (needs PyYAML) resolves
every emit and output against the synthetic payloads and the values pinned in `fixtures/expect.json`.
For `email`, the fixtures are the kernel's fetch answer (`fetch_email.json`: `messages` and `cursor`) and one message
per trigger case, as `for_each` binds it.
`python3 tests/check_doku_mock.py` (stdlib) checks the DOKU mock: its signatures equal the vectors the kernel is
tested with, a simulated payment reaches a hook signed so that the receiver recomputes it, and a simulated refund
arrives as a signed notification of type REFUND (never money in).
`python3 tests/check_doku_hosted_mock.py` (PyYAML) checks the `doku_hosted` mock against `connector.rk`: requests built and signed from the manifest, each brand's own key only, the GET without a Digest line and the escaped document name, and signed entries with exactly the emitted fields and the contract's signs.
`python3 tests/check_rangka_whatsapp_mock.py` (PyYAML) checks the `rangka_whatsapp` mock against `connector.rk`: requests built from the manifest, a key sent once, opt-out, stop, pause, unapproved template, cap, the retried codes, and signed events carrying every emitted field.
`python3 tests/check_xendit_mock.py` (stdlib) checks the Xendit mock: Basic auth, one VA per invoice, a closed or single-use VA
and a dynamic QR paid once, and callbacks that carry the token and every field the connector's triggers emit from.
`python3 tests/check_midtrans_mock.py` (stdlib) checks the Midtrans mock: its `signature_key` equals the vector the kernel is
tested with (`midtrans/fixtures/signature_vector.txt`), Snap and the Core API answer in Midtrans's shape with every field
the connector's outputs read, one transaction per order id, and simulated payments, expiries and refunds arrive as
notifications the receiver verifies from the body alone. Only the order id, the status code and the gross amount are
signed, so the connector keys on the order id and reads paid, the status and refunds from Midtrans's own answer
(`confirmed`); the trigger fixtures carry that answer next to the body.
`python3 tests/check_bca_mock.py` (PyYAML and the `openssl` command) checks the BCA mock against `connector.rk`: the B2B
token request built and RSA-signed from `auth.token_*`, each statement and balance call HMAC-SHA512-signed from
`auth.sign`, the poll's window, cursor, for_each and emit as written, dedupe of a second poll, a third equal line
arriving as a new event, catch-up after an outage, and the refusals (another key, a changed body, a repeated
`X-EXTERNAL-ID`, a window past 31 days, an unknown token). `python3 tests/check_flip_mock.py` (PyYAML and `openssl`)
runs a payroll batch through the Flip mock from `connector.rk`: account checks, signed transfers whose body is Flip's
signature payload byte for byte, a retried line paid once, DONE and CANCELLED callbacks read as the trigger declares
them, a redelivery deduplicated, a wrong token refused, a cancelled line sent again, and the batch reconciled against
the deposit. Both make a key pair per run in a temporary folder.
`moka/mock/moka_mock.py` stands in for the Moka API (outlets and latest transactions from fixtures, Bearer token, the
`since` window, `next_url` pages, `--day` to move a fixture to any date) and its `poll` command reads it the way the
kernel's poll trigger does and hands each event, in the trigger's emit shape, to the tenant's flow
`moka_transaction_staged` (the kernel calls `api.mokapos.com` only, so a local kernel cannot poll the mock itself).
`python3 tests/check_moka_mock.py` (stdlib) checks it. `python3 tests/check_shopee_mock.py` and
`python3 tests/check_tiktok_shop_mock.py` (stdlib) check the two marketplace mocks the same way: signatures against the
vendors' documented examples, token refresh, paging, the order lifecycle flags, signed pushes, that `poll` emits
exactly the fields of the triggers, and that the relay refuses a host outside the spec's `hosts:` before it sends
anything. Juragan's local end-to-end demo uses the mocks with dummy keys.

Until the kernel runs connectors, the retail and F&B apps read POS data from export files (rangka-apps
`moka_item_details`, `loyverse_receipts`, `pos_sales_file`); the two POS specs above are what a scheduled flow will call.

ESB (ESB POS, ESB Core) has no connector here: ESB publishes neither an API reference nor the layout of its export
files (research in Juragan's reports/keputusan-riset/esb-connector.md, 19 Nov 2026). Its sales come in through
rangka-apps `pos_sales_file`, after `scripts/pos_export_to_template.py` converts the export with a mapping written from
the first real file (`examples/pos-mappings`). A connector follows once ESB documents a partner API.

Planned, in rough order: e-Faktur / Coretax, Blibli, Lazada,
GoFood / GrabFood, Accurate / Jurnal import.

A payment connector ends in a `payment` whose `gateway_ref` is held by one live payment at a time in rangka-apps
(`gateway_ref_claim`): one invoice is never paid twice by a repeated callback, and a cancelled payment gives its id
back. The flow below is for `xendit.va_paid`; the same steps serve `qr_paid` and `invoice_paid`, whose callbacks also
arrive for non-payments (an `EXPIRED` link, a QR that did not succeed), which is what `if: event.paid` filters out.
rangka-apps ships these steps as `modules/payments/flows/payment_from_xendit_{va,qr,invoice}.rk` (ready, not active until
the kernel runs connectors; day_one feeds them synthetic callbacks through `POST /api/v1/flows/<name>/run`).

```yaml
# a site flow until ports land (contract 0002 §B); modules will call payment.* ports instead of xendit.*
on: xendit.va_paid
if: event.paid            # the trigger fires for every callback; only a completed payment records money
idempotency: event.gateway_ref
steps:
  # a live payment already holds this gateway id: the callback came again, do nothing (the flow's `idempotency:` is
  # read but not enforced by the kernel yet, so this step and the claim below are the guard)
  - {find: payment, where: "gateway_ref == event.gateway_ref && docstatus != 2", as: done}
  # only a submitted invoice (docstatus 1): a callback for a cancelled invoice (or its amended "-1") records nothing
  - {find: sales_invoice, where: "name == event.external_id && docstatus == 1", as: inv}
  # drafts already made for this invoice have not lowered outstanding yet: allocate only what is still open after them
  - {find_all: payment, where: "docstatus == 0 && reference == event.external_id", as: drafts}
  - create: payment
    if: done == null && inv != null
    set:
      direction: "'receive'"
      customer: inv.customer
      amount: event.paid_amount
      method: event.method
      gateway: "'xendit'"
      gateway_ref: event.gateway_ref
      reference: inv.name
      allocations: "min(event.paid_amount, inv.outstanding - drafts.map(p, p.allocated_total).sum()) > 0 ? [{'sales_invoice': inv.name, 'amount': min(event.paid_amount, inv.outstanding - drafts.map(p, p.allocated_total).sum())}] : []"
    as: pay
  # a payment made inside a flow does not run rangka-apps' claim flows (the kernel does not nest flows), so the flow
  # claims the id itself, as payment_gateway_claim_created does: a claim left by a deleted draft is taken over, else
  # a new claim, which the unique index refuses for the second of two racing callbacks
  - {find: gateway_ref_claim, where: gateway_ref == event.gateway_ref, as: held}
  - update: held
    if: done == null && inv != null && held != null
    set: {payment: pay.name}
  - create: gateway_ref_claim
    if: done == null && inv != null && held == null
    set: {gateway_ref: event.gateway_ref, payment: pay.name}
```

## How a connector is used

A connector is installed per site; its secrets come from `${ENV}` values, never from the file. Apps use it from
flows — the CRM app turns an incoming WhatsApp message into a lead and an activity:

```yaml
# rangka-apps/apps/crm/flows/whatsapp_to_lead.rk (excerpt)
on: whatsapp_business.message_received
steps:
  - {find: lead, where: phone == event.from, as: lead}
  - if: lead == null
    create: lead
    set: {lead_name: event.profile_name, phone: event.from, source: "'whatsapp'"}
idempotency: event.message_id
```

Connectors are different from **drivers** in `system.rk`: SMTP, FCM push and SMS deliver the system's own
notifications, while connectors integrate the business with outside services. They are also different from
`omilo-pieces`, the AI-facing tools of Omilo; Omilo reaches outside systems through Rangka over MCP.

## Writing a connector

Create `<name>/connector.rk` with the schema line
`# yaml-language-server: $schema=https://rangka-os.github.io/rangka-os/schema/0.4/connector.json` and declare `auth` (fields marked
`secret: true`), `triggers` (`via: webhook` with verification, or `via: poll` naming the `action` to send, with
`input`, `cursor` and optionally `each` for one call per outlet; `for_each` and `emit` mapping) and `actions`
(request, response mapping, `retry`). A mail connector (rangka-os contract 0068, like `email`) declares its servers
once in a `mail:` block and its actions say `mail: fetch` or `mail: send` instead of `request:`. A device connector
(rangka-os contract 0138, like `barcode_scanner`) has only `via: device` triggers, named `<device>.<event>`, with `emit`
over the read's data; `auth: {type: none}` and no actions, because rangka-edge runs it at the outlet and never holds
the organisation's keys. Validate it together
with the apps:

```bash
python3 ../rangka-os/tools/rangka_validate.py ../rangka-apps/apps --site ../rangka-apps/sites/kopi-senja --connectors .
```

Schema: [rangka-os/schema/0.4/connector.json](https://github.com/rangka-os/rangka-os/blob/main/schema/0.4/connector.json).

## Contributing

Each new connector needs the vendor's official API docs linked in `docs:`, every secret marked `secret: true`, an
idempotency key for each trigger, and a flow example in rangka-apps that uses it.

## Licence

Elastic License 2.0 (ELv2), see `LICENSE`. Copyright 2026 Saga Tekno Studio. The code is public and free to
self-host, change and use in your own business. You may not offer it to others as a hosted or managed service;
partners who want to host Rangka for clients need a partner agreement with Saga. Rangka Cloud is the only
closed part. Contributions need a contributor agreement (to be published).
