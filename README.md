# bad-deed-validator
AI-powered deed validation with deterministic checks
# Bad Deed Validator

## Overview
This system processes OCR deed data using an LLM but validates it deterministically.

## Key Idea
LLM output is untrusted → validation is strict.

## Features
- LLM parsing
- County normalization
- Tax calculation
- Date validation
- Money validation

## Failure Handling
- Rejects invalid data immediately

## API
Run:
uvicorn app:app --reload

Endpoint:
POST /validate-deed
