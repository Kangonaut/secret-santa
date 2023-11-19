# Input

This is the directory you should place your constraint files in. The constraint file should be written in JSON format.
Every participating person should be listed as a JSON property alongside all the people she/he is not allowed to choose
as her/his atnas, in form of a JSON list.

## Example

The participating people are: Alice, Bob, Chad and Dirk.
Dirk is not allowed to choose Bob. Everything else is up to chance.

```json
{
  "Bob": [],
  "Alice": [],
  "Chad": [],
  "Dirk": [
    "Bob"
  ]
}
```