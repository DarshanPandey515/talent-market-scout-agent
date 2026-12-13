import { useState } from "react";
import { Input } from "@/components/motion/input";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/motion/card";
import { PressButton } from "@/components/ui/press-button";
import { HiringPreferences } from "./hiring-preferences";
import type { Plan } from "@/lib/scout-types";
export function PlanEditor({
  plan,
  busy,
  onSave,
  onCancel,
}: {
  plan: Plan;
  busy: boolean;
  onSave: (plan: Plan) => void;
  onCancel: () => void;
}) {
  const [titles, setTitles] = useState(plan.title_variants.join(", "));
  const [edited, setEdited] = useState(plan);
  return (
    <Card size="compact">
      <CardHeader>
        <CardTitle as="h3">Edit search plan</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="plan-editor"
          onSubmit={(event) => {
            event.preventDefault();
            onSave({
              ...edited,
              title_variants: titles
                .split(",")
                .map((value) => value.trim())
                .filter(Boolean),
            });
          }}
        >
          <Input
            label="Job titles, separated by commas"
            value={titles}
            onChange={setTitles}
            required
            disabled={busy}
          />
          <Input
            label="Location"
            value={edited.location}
            onChange={(location) => setEdited({ ...edited, location })}
            required
            disabled={busy}
          />
          <Input
            label="Country code"
            value={edited.country_code}
            maxLength={2}
            minLength={2}
            onChange={(value) =>
              setEdited({ ...edited, country_code: value.toLowerCase() })
            }
            required
            disabled={busy}
          />
          <div className="field-row">
            <Input
              label="Posting age in days"
              type="number"
              min={1}
              max={90}
              value={String(edited.max_days_old)}
              onChange={(value) =>
                setEdited({ ...edited, max_days_old: Number(value) })
              }
              required
              disabled={busy}
            />
            <Input
              label="Results per page"
              type="number"
              min={1}
              max={50}
              value={String(edited.results_per_page)}
              onChange={(value) =>
                setEdited({ ...edited, results_per_page: Number(value) })
              }
              required
              disabled={busy}
            />
          </div>
          <Input
            label="Target relevant postings"
            type="number"
            min={1}
            max={500}
            value={String(edited.target_postings ?? 50)}
            onChange={(value) =>
              setEdited({ ...edited, target_postings: Number(value) })
            }
            disabled={busy}
            required
          />
          <Input
            label="Required terms, separated by commas"
            value={edited.inclusions?.join(", ") || ""}
            onChange={(value) =>
              setEdited({
                ...edited,
                inclusions: value
                  .split(",")
                  .map((item) => item.trim())
                  .filter(Boolean),
              })
            }
            disabled={busy}
          />
          <Input
            label="Excluded roles, separated by commas"
            value={edited.exclusions?.join(", ") || ""}
            onChange={(value) =>
              setEdited({
                ...edited,
                exclusions: value
                  .split(",")
                  .map((item) => item.trim())
                  .filter(Boolean),
              })
            }
            disabled={busy}
          />
          <HiringPreferences
            seniority={edited.seniority || ""}
            workMode={edited.work_mode || ""}
            currency={edited.currency || ""}
            remoteScope={edited.remote_scope || ""}
            setSeniority={(value) => setEdited({ ...edited, seniority: value })}
            setWorkMode={(value) => setEdited({ ...edited, work_mode: value })}
            setCurrency={(value) => setEdited({ ...edited, currency: value })}
            setRemoteScope={(value) =>
              setEdited({ ...edited, remote_scope: value })
            }
            disabled={busy}
          />
          <div className="action-row">
            <PressButton
              type="submit"
              state={busy ? "loading" : "idle"}
              loadingText="Starting search…"
            >
              Save and search
            </PressButton>
            <PressButton variant="ghost" onClick={onCancel} disabled={busy}>
              Cancel
            </PressButton>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
