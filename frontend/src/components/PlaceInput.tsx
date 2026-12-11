import { useEffect, useRef, useState } from "react";
import { geocode } from "../api";
import type { Place } from "../types";

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

export default function PlaceInput({ label, value, onChange }: Props) {
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const skipNext = useRef(false);

  // Search 400 ms after the person stops typing
  useEffect(() => {
    if (skipNext.current) {
      skipNext.current = false;
      return;
    }
    if (text.trim().length < 3) {
      setOptions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        setError("");
        const places = await geocode(text.trim());
        setOptions(places);
        setOpen(true);
      } catch (e) {
        setError((e as Error).message);
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [text]);

  function pick(place: Place) {
    skipNext.current = true;
    setText(place.label);
    setOpen(false);
    onChange(place);
  }

  return (
    <div className="field">
      <label>{label}</label>
      <input
        type="text"
        value={text}
        placeholder="Type a city or address"
        onChange={(e) => {
          setText(e.target.value);
          if (value) onChange(null); // typing again clears the chosen place
        }}
        onFocus={() => options.length > 0 && setOpen(true)}
      />
      {value && <span className="ok">✓ location set</span>}
      {error && <span className="error-text">{error}</span>}
      {open && options.length > 0 && (
        <ul className="suggestions">
          {options.map((p, i) => (
            <li key={i} onMouseDown={() => pick(p)}>
              {p.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
