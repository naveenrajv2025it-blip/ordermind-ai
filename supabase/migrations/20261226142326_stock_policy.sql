-- Sales and recipe quantities each have three decimal places.
alter table bakery.inventory_movements
    alter column quantity_delta type numeric(30,6),
    add column action text check (action in ('receive','production')),
    add constraint movement_direction check (
        action is null or
        (action = 'receive' and order_id is null and quantity_delta > 0) or
        (action = 'production' and order_id is not null and quantity_delta < 0)
    );

create unique index one_production_per_ingredient
    on bakery.inventory_movements (order_id, ingredient_id)
    where action = 'production';

alter table bakery.ingredients add column low_threshold numeric(12,3)
    not null default 0 check (low_threshold >= 0 and low_threshold <> 'NaN');

-- Starting reorder levels for the sample catalog, in each ingredient's unit.
update bakery.ingredients set low_threshold = case
    when unit = 'g' and name = 'Flour' then 500
    when unit = 'g' and name in ('Butter','Sugar') then 250
    when unit = 'ml' and name = 'Milk' then 500
    when unit = 'g' and name = 'Cocoa' then 50
    when unit = 'g' and name in ('Yeast','Baking powder') then 10
    when unit = 'ml' and name = 'Vanilla extract' then 10
    else 0 end;
