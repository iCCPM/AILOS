# @ailos/contracts

Command / Query TypeScript 契约。字段名与 [AILOS_DATABASE_SCHEMA.md](../../docs/AILOS_DATABASE_SCHEMA.md) **逐字一致**。

- `schema.ts` — 表/实体类型
- `queries.ts` — 五页 Query
- `commands.ts` — Web 可发的命令桩
- `schema-fields.ts` — mock 静态对照用必填键列表

Web（`apps/web`）只消费本包与 mock，禁止依赖 `packages/domain`。
