<?php

function greet($name)
{
    $text = "Hello, " . $name;
    return $text;
}

class Counter
{
    private $count = 0;

    public function add($step)
    {
        $this->count = $this->count + $step;
        return $this->count;
    }
}
