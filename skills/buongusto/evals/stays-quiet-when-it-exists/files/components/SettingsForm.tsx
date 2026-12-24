import { Button } from "./ui/button";

export function SettingsForm({ onSave, onCancel }: { onSave: () => void; onCancel: () => void }) {
  return (
    <form onSubmit={(e) => { e.preventDefault(); onSave(); }}>
      <label>Name <input name="name" /></label>
      <Button type="submit">Salva</Button>
    </form>
  );
}
