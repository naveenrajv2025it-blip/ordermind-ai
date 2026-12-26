export default function OrderLanguage({ languages, value, onChange, disabled }) {
  return <label className="row">
    Order language
    <select value={value} disabled={disabled} onChange={event => onChange(event.target.value)}>
      <option value="">Detect speech · English preview</option>
      {Object.entries(languages).map(([code, language]) =>
        <option key={code} value={code}>{language.label}</option>)}
      <option value="tanglish">Tanglish · Tamil preview</option>
    </select>
  </label>
}
