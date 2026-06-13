# Subagent Rollout Plan

## Agent A: Analyzer Core

Owns `mra/analysis/`, `mra/parsing/`, and reporting commands. Goal: make the no-browser replay analysis path easy to verify.

## Agent B: Calculator Bridge

Owns `mra/calculator/` and calculator tests. Goal: keep iKneeData integration optional, cached, and resilient to selector drift. Secondary goal: evaluate the native calculator from the legacy tool without changing defaults until parity is proven.

## Agent C: Product/Public Surface

Owns README, CLI naming, examples, and release docs. Goal: make a fresh public repo understandable without private context.

## Agent D: Experimental Practice

Owns any future `mra/practice/` extraction. Goal: keep Dolphin/practice-mode code optional, documented, and testable without requiring a local emulator.
