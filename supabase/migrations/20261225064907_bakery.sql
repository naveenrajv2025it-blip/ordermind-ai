create schema bakery;
revoke all on schema bakery from public;

create table bakery.products (
    id uuid primary key default gen_random_uuid(),
    name text not null check (btrim(name) <> ''),
    aliases text[] not null default '{}',
    unit text not null check (unit in ('piece','kg')),
    active boolean not null default true,
    created_at timestamptz not null default now(),
    unique (id, unit)
);
create unique index products_name on bakery.products (lower(name));

create table bakery.customers (
    id uuid primary key default gen_random_uuid(),
    name text,
    phone text,
    email text,
    created_at timestamptz not null default now(),
    check (num_nonnulls(name, phone, email) > 0)
);

-- The confirmation UUID also identifies retries. Preserve the reviewed wording.
create table bakery.orders (
    id uuid primary key,
    customer_id uuid references bakery.customers,
    draft jsonb not null check (draft @> '{"needs_clarification":false,"clarification_questions":[]}'
        and jsonb_array_length(draft->'items') > 0),
    product_ids uuid[] not null check (cardinality(product_ids) > 0
        and cardinality(product_ids) = jsonb_array_length(draft->'items')),
    created_at timestamptz not null default now()
);
create index orders_customer on bakery.orders (customer_id);
create index orders_recent on bakery.orders (created_at desc, id desc);

create table bakery.order_items (
    order_id uuid references bakery.orders,
    line_no integer check (line_no > 0),
    product_id uuid not null,
    quantity numeric(12,3) not null check (quantity > 0 and quantity <> 'NaN'),
    unit text not null,
    instructions text,
    created_at timestamptz not null default now(),
    primary key (order_id, line_no),
    foreign key (product_id, unit) references bakery.products (id, unit),
    check (unit <> 'piece' or quantity = trunc(quantity))
);
create index items_product on bakery.order_items (product_id);

create table bakery.ingredients (
    id uuid primary key default gen_random_uuid(),
    name text unique not null check (btrim(name) <> ''),
    unit text not null check (unit in ('g','ml','piece')),
    created_at timestamptz not null default now(),
    unique (id, unit)
);

-- Ingredient consumption per one sales unit of the product.
create table bakery.recipes (
    product_id uuid references bakery.products,
    ingredient_id uuid,
    quantity numeric(12,3) not null check (quantity > 0 and quantity <> 'NaN'),
    unit text not null,
    created_at timestamptz not null default now(),
    primary key (product_id, ingredient_id),
    foreign key (ingredient_id, unit) references bakery.ingredients (id, unit)
);
create index recipes_ingredient on bakery.recipes (ingredient_id);

create table bakery.inventory_movements (
    id uuid primary key default gen_random_uuid(),
    ingredient_id uuid not null,
    order_id uuid references bakery.orders,
    quantity_delta numeric(12,3) not null check (quantity_delta <> 0 and quantity_delta <> 'NaN'),
    unit text not null,
    reason text not null check (btrim(reason) <> ''),
    created_at timestamptz not null default now(),
    foreign key (ingredient_id, unit) references bakery.ingredients (id, unit)
);
create index movements_ingredient on bakery.inventory_movements (ingredient_id, created_at);
create index movements_order on bakery.inventory_movements (order_id);

-- Private schema. Only the table owner connects from the local FastAPI service.
alter table bakery.products enable row level security;
alter table bakery.customers enable row level security;
alter table bakery.orders enable row level security;
alter table bakery.order_items enable row level security;
alter table bakery.ingredients enable row level security;
alter table bakery.recipes enable row level security;
alter table bakery.inventory_movements enable row level security;
