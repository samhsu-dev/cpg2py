<?php

require_once "lib.php";

function run($input)
{
    $message = greet($input);
    $counter = new Counter();
    $total = $counter->add(2);
    echo $message;
    log_value($total);
    return $total;
}

run($_GET["name"]);
