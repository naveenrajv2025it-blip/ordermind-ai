export default function Draft({ draft }) {
  return <div className="draft">
    <b>{Object.values(draft.customer).filter(Boolean).join(' · ') || 'No customer details'}</b>
    {draft.items.map((item, i) => <div key={i}>
      {item.quantity} {item.unit} × {item.product_name} {item.instructions && ' · ' + item.instructions}
    </div>)}
    <div>{Object.values(draft.delivery).filter(Boolean).join(' · ')}</div>
    <div>{draft.special_instructions.join(' · ')}</div>
  </div>
}
