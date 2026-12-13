# impex-check

Um linter/validador pequeno de arquivos Impex do SAP Commerce Cloud (Hybris), em Python puro — sem dependências, só a biblioteca padrão.

A small CLI linter/validator for SAP Commerce Cloud (Hybris) Impex files, in pure Python — standard library only, no dependencies.

## O que ele verifica / What it checks

- Sintaxe de cabeçalho `INSERT` / `UPDATE` / `REMOVE` / `INSERT_UPDATE`
- Linha de dados sem `;` no final
- Número de colunas diferente do cabeçalho
- Chave duplicada em `INSERT_UPDATE` (primeira coluna)
- `$macro` usada mas não definida
- `$macro` definida mas nunca usada (aviso)
- Linha de dados antes de qualquer cabeçalho
- Linhas vazias são ignoradas; linhas que começam com `#` são comentários

## Instalação / Install

```bash
pip install .
# ou, sem instalar, direto do repositório:
python -m impex_check examples/good.impex
```

Depois de instalado, o comando `impex-check` fica disponível:

```bash
impex-check file.impex
```

## Uso / Usage

```bash
# um arquivo — saída legível, código de saída 1 se houver erro
impex-check catalog.impex

# vários arquivos
impex-check a.impex b.impex

# saída em JSON
impex-check --json catalog.impex

# sem instalar, como módulo
python -m impex_check catalog.impex
```

Código de saída: `1` quando há erro, `0` quando está limpo. Avisos (warnings) sozinhos não falham a verificação.

## Exemplo / Example

`examples/good.impex` — válido:

```impex
$lang=en
$productCatalog=Default

INSERT_UPDATE Product;code[unique=true];name[lang=$lang];catalogVersion(catalog(id),version)[unique=true]
;prod-001;T-Shirt;$productCatalog:Staged
;prod-002;Jeans;$productCatalog:Staged
```

```bash
$ impex-check examples/good.impex
examples/good.impex: OK
```

`examples/bad.impex` — com erros:

```bash
$ impex-check examples/bad.impex
examples/bad.impex:
  3: warning: [unused-macro] Macro $unused is defined but never used.
  7: error: [missing-semicolon] Data line must end with ';'.
  8: error: [missing-semicolon] Data line must end with ';'.
  8: error: [column-count] Expected 3 columns for this header, found 2.
  9: error: [duplicate-key] Duplicate INSERT_UPDATE key 'prod-001' in this block.
  10: error: [undefined-macro] Macro $missing is used but never defined.
```

## Testes / Tests

```bash
python -m pytest tests/ -q
# sem pytest:
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Licença / License

MIT — ver `LICENSE`.

Autor / Author: Charles Gonçalves Aires — https://github.com/cgaires
