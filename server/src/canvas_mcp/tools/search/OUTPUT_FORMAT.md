# search output format

Why: [search.md](../../../../../docs/design/search.md#tool-output).

```
<results query="gradient descent step size" count="1">
<hit rank="1" ref="file:12" course="41332" chunk_id="41332:file:12:0" pages="3-5" label="Slides 3-5">
<title>Lecture 4</title>
<url>https://canvas.example/courses/41332/files/12</url>
<passage>
...chunk text, verbatim Markdown...
</passage>
</hit>
</results>
```

`pages`, `label` and `<url>` are left out when absent. `ref` is `course` for the syllabus.
Use `chunk_id` to look up links with `graph_links` when that tool is enabled.

Escaping: attributes escape `"` as `&quot;` and `<` as `&lt;`; title and url escape `<`.
Passages are verbatim except `<results`, `<hit`, `<passage`, `<context` and their closing tags
(any case), whose `<` becomes `&lt;`.

Passages are not valid XML, so match `<hit ` lines instead of using an XML parser:

```python
HIT_LINE = re.compile(
    r'^<hit rank="(?P<rank>\d+)" ref="(?P<ref>[^"]*)" course="(?P<course>[^"]*)"'
    r' chunk_id="(?P<chunk_id>[^"]*)"'
    r'(?: pages="(?P<pages>[^"]*)")?(?: label="(?P<label>[^"]*)")?>$',
    re.MULTILINE,
)
value = match["ref"].replace("&lt;", "<").replace("&quot;", '"')
```
