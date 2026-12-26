insert into bakery.products (name, unit, aliases) values
('Chocolate Cake','piece',array['chocolate cakes','சாக்லேட் கேக்','சாக்லேட் கேக்குகள்']),
('Vanilla Cake','piece',array['vanilla cakes','வெண்ணிலா கேக்','வெண்ணிலா கேக்குகள்']),
('Butter Biscuits','kg',array['butter biscuit','பட்டர் பிஸ்கட்']),
('Milk Bun','piece',array['milk buns','bun','buns','பன்'])
on conflict do nothing;

insert into bakery.ingredients (name, unit, low_threshold) values
('Flour','g',500), ('Sugar','g',250), ('Butter','g',250), ('Milk','ml',500), ('Cocoa','g',50),
('Vanilla extract','ml',10), ('Yeast','g',10), ('Baking powder','g',10)
on conflict do nothing;

insert into bakery.recipes (product_id, ingredient_id, quantity, unit)
select p.id, i.id, r.amount, i.unit
from (values
    ('Chocolate Cake','Flour',180), ('Chocolate Cake','Cocoa',40),
    ('Chocolate Cake','Butter',100), ('Chocolate Cake','Milk',200),
    ('Chocolate Cake','Sugar',150), ('Chocolate Cake','Baking powder',8),
    ('Vanilla Cake','Flour',200), ('Vanilla Cake','Butter',110),
    ('Vanilla Cake','Milk',200), ('Vanilla Cake','Sugar',140),
    ('Vanilla Cake','Vanilla extract',5), ('Vanilla Cake','Baking powder',8),
    ('Butter Biscuits','Flour',530), ('Butter Biscuits','Butter',350),
    ('Butter Biscuits','Sugar',200), ('Milk Bun','Flour',45),
    ('Milk Bun','Sugar',6), ('Milk Bun','Milk',25),
    ('Milk Bun','Yeast',0.7), ('Milk Bun','Butter',4)
) as r(product, ingredient, amount)
join bakery.products p on p.name = r.product
join bakery.ingredients i on i.name = r.ingredient
on conflict do nothing;
