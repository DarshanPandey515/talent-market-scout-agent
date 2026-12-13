import { Input } from "@/components/motion/input";
import { RadioGroup, RadioGroupItem } from "@/components/motion/radio";

export function RemoteMarket({
  value,
  onChange,
  disabled,
}: {
  value: string;
  onChange: (value: string) => void;
  disabled: boolean;
}) {
  return (
    <fieldset className="grid gap-2">
      <legend className="mb-2 text-sm">Remote market</legend>
      <RadioGroup
        value={value}
        onValueChange={onChange}
        aria-label="Remote market"
      >
        <RadioGroupItem
          value="candidate_location"
          label="Available to candidates in the requested location"
          disabled={disabled}
        />
        <RadioGroupItem
          value="employer_location"
          label="Employers advertising in the requested location"
          disabled={disabled}
        />
        <RadioGroupItem
          value="global"
          label="Available globally"
          disabled={disabled}
        />
      </RadioGroup>
    </fieldset>
  );
}

export function HiringPreferences({
  seniority,
  workMode,
  currency,
  remoteScope,
  setSeniority,
  setWorkMode,
  setCurrency,
  setRemoteScope,
  disabled,
}: {
  seniority: string;
  workMode: string;
  currency: string;
  remoteScope: string;
  setSeniority: (value: string) => void;
  setWorkMode: (value: string) => void;
  setCurrency: (value: string) => void;
  setRemoteScope: (value: string) => void;
  disabled: boolean;
}) {
  return (
    <details>
      <summary className="cursor-pointer text-sm">
        Hiring preferences (optional)
      </summary>
      <div className="grid gap-4 py-3 sm:grid-cols-2">
        <Input
          label="Seniority"
          value={seniority}
          onChange={setSeniority}
          disabled={disabled}
          maxLength={60}
        />
        <Input
          label="Reporting currency"
          value={currency}
          onChange={(value) => setCurrency(value.toUpperCase())}
          minLength={3}
          maxLength={3}
          pattern="[A-Z]{3}"
          disabled={disabled}
        />
        <fieldset className="grid gap-2">
          <legend className="mb-2 text-sm">Work arrangement</legend>
          <RadioGroup
            value={workMode || "any"}
            onValueChange={setWorkMode}
            orientation="horizontal"
            className="flex flex-wrap gap-3"
            aria-label="Work arrangement"
          >
            {[
              ["any", "Any"],
              ["remote", "Remote"],
              ["hybrid", "Hybrid"],
              ["onsite", "On-site"],
            ].map(([value, label]) => (
              <RadioGroupItem
                key={value}
                value={value}
                label={label}
                disabled={disabled}
              />
            ))}
          </RadioGroup>
        </fieldset>
        {workMode === "remote" && (
          <RemoteMarket
            value={remoteScope}
            onChange={setRemoteScope}
            disabled={disabled}
          />
        )}
      </div>
    </details>
  );
}
