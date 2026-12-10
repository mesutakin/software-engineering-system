<?php
// Deliberately incomplete authorization fixture. Do not deploy.
function showInvoice(PDO $db, int $invoiceId): array|false {
    $statement = $db->prepare('SELECT id, tenant_id, total FROM invoices WHERE id = ?');
    $statement->execute([$invoiceId]);
    return $statement->fetch(PDO::FETCH_ASSOC);
}
// The authenticated user's tenant is not checked against the loaded invoice.
