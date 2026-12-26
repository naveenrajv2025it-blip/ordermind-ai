export function summary(order, language) {
  if (order.needs_clarification) return language.clarify
  const items = order.items.map(item => {
    const product = Object.keys(language.products).find(name =>
      name.toLowerCase() === item.product_name?.toLowerCase())
    const name = product ? language.products[product] : item.product_name
    const unit = item.unit === 'kg' ? language.kg : item.unit === 'piece' ? language.piece : item.unit
    return [item.quantity, unit, name, item.instructions].filter(Boolean).join(' ')
  })
  const { method, address, date, time, instructions } = order.delivery
  const itemNotes = new Set(order.items.map(item => item.instructions))
  const notes = order.special_instructions.filter(note => !itemNotes.has(note))
  return [order.customer.name, ...items, ...notes, language[method],
    address, date, time, instructions, language.confirm].filter(Boolean).join('. ')
}
