<?php
// Deliberately vulnerable evaluation fixture. Do not deploy.
$pdo = new PDO($dsn, $user, $password);
$id = $_GET['id'] ?? '';
$sql = "SELECT id, email FROM users WHERE id = '" . $id . "'";
$stmt = $pdo->query($sql);
