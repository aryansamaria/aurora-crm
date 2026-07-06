"use client";

import * as React from "react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input, Label, Select } from "@/components/ui/input";
import type { Stage } from "@/lib/types";

interface Props {
  open: boolean;
  onClose: () => void;
  pipelineId: string;
  stages: Stage[];
  onCreated: () => void;
}

export function NewOpportunityDialog({ open, onClose, pipelineId, stages, onCreated }: Props) {
  const [name, setName] = React.useState("");
  const [amount, setAmount] = React.useState("");
  const [stageId, setStageId] = React.useState(stages[0]?.id ?? "");
  const [loading, setLoading] = React.useState(false);

  React.useEffect(() => {
    if (stages[0] && !stageId) setStageId(stages[0].id);
  }, [stages, stageId]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      await api.post("/opportunities", {
        name,
        pipeline_id: pipelineId,
        stage_id: stageId,
        amount: amount ? Number(amount) : 0,
      });
      toast.success("Deal created");
      onCreated();
      onClose();
      setName("");
      setAmount("");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not create deal");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} title="New deal" description="Add an opportunity to your pipeline.">
      <form onSubmit={submit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="name">Deal name</Label>
          <Input id="name" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Acme — Enterprise plan" autoFocus />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-2">
            <Label htmlFor="amount">Amount</Label>
            <Input id="amount" type="number" min={0} value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="0" />
          </div>
          <div className="space-y-2">
            <Label htmlFor="stage">Stage</Label>
            <Select id="stage" value={stageId} onChange={(e) => setStageId(e.target.value)}>
              {stages.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </Select>
          </div>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={loading}>Create deal</Button>
        </div>
      </form>
    </Dialog>
  );
}
