"use client";

import * as React from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  DndContext, DragOverlay, PointerSensor, useSensor, useSensors,
  useDroppable, useDraggable, type DragStartEvent, type DragEndEvent,
} from "@dnd-kit/core";
import { toast } from "sonner";
import { GripVertical, Plus } from "lucide-react";
import { api } from "@/lib/api";
import { cn, formatCompactCurrency, formatCurrency } from "@/lib/utils";
import { PageHeader } from "@/components/shell/page-header";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { NewOpportunityDialog } from "@/components/opportunities/new-opportunity-dialog";
import type { KanbanBoard, KanbanCard, Pipeline } from "@/lib/types";

function Card({ card, currency }: { card: KanbanCard; currency: string }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: card.id, data: card });
  return (
    <div
      ref={setNodeRef}
      {...attributes}
      {...listeners}
      className={cn(
        "group cursor-grab rounded-lg border border-border bg-card p-3 shadow-subtle transition-shadow hover:shadow-card active:cursor-grabbing",
        isDragging && "opacity-40",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium leading-snug">{card.name}</p>
        <GripVertical className="size-4 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100" />
      </div>
      <p className="mt-2 text-sm font-semibold text-foreground">{formatCurrency(card.amount, currency)}</p>
      <div className="mt-2 flex items-center justify-between">
        <Badge variant="muted" className="text-[10px]">{card.probability}%</Badge>
        {card.priority !== "medium" && (
          <Badge
            variant={card.priority === "urgent" || card.priority === "high" ? "warning" : "secondary"}
            className="text-[10px] capitalize"
          >
            {card.priority}
          </Badge>
        )}
      </div>
    </div>
  );
}

function Column({ column, currency }: { column: KanbanBoard["columns"][number]; currency: string }) {
  const { setNodeRef, isOver } = useDroppable({ id: column.stage.id });
  return (
    <div className="flex w-72 shrink-0 flex-col">
      <div className="mb-2 flex items-center justify-between px-1">
        <div className="flex items-center gap-2">
          <span className="size-2 rounded-full" style={{ background: column.stage.color }} />
          <span className="text-sm font-semibold">{column.stage.name}</span>
          <Badge variant="muted" className="text-[10px]">{column.count}</Badge>
        </div>
        <span className="text-xs font-medium text-muted-foreground">{formatCompactCurrency(column.total_amount, currency)}</span>
      </div>
      <div
        ref={setNodeRef}
        className={cn(
          "flex min-h-[120px] flex-1 flex-col gap-2 rounded-xl border border-transparent bg-secondary/40 p-2 transition-colors",
          isOver && "border-primary/40 bg-primary/5",
        )}
      >
        {column.cards.map((c) => <Card key={c.id} card={c} currency={currency} />)}
        {column.cards.length === 0 && (
          <p className="py-6 text-center text-xs text-muted-foreground">Drop deals here</p>
        )}
      </div>
    </div>
  );
}

export default function PipelinePage() {
  const qc = useQueryClient();
  const [pipelineId, setPipelineId] = React.useState<string | null>(null);
  const [activeCard, setActiveCard] = React.useState<KanbanCard | null>(null);
  const [newOpen, setNewOpen] = React.useState(false);
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }));

  const pipelines = useQuery({ queryKey: ["pipelines"], queryFn: () => api.get<Pipeline[]>("/pipelines") });

  React.useEffect(() => {
    if (!pipelineId && pipelines.data?.length) {
      setPipelineId(pipelines.data.find((p) => p.is_default)?.id ?? pipelines.data[0].id);
    }
  }, [pipelines.data, pipelineId]);

  const board = useQuery({
    queryKey: ["board", pipelineId],
    queryFn: () => api.get<KanbanBoard>(`/pipelines/${pipelineId}/board`),
    enabled: !!pipelineId,
  });

  function onDragStart(e: DragStartEvent) {
    setActiveCard(e.active.data.current as KanbanCard);
  }

  async function onDragEnd(e: DragEndEvent) {
    setActiveCard(null);
    const card = e.active.data.current as KanbanCard;
    const targetStage = e.over?.id as string | undefined;
    if (!targetStage || !board.data) return;
    const current = board.data.columns.find((c) => c.cards.some((x) => x.id === card.id));
    if (current?.stage.id === targetStage) return;

    // optimistic update
    qc.setQueryData<KanbanBoard>(["board", pipelineId], (old) => {
      if (!old) return old;
      const columns = old.columns.map((col) => ({
        ...col,
        cards: col.cards.filter((x) => x.id !== card.id),
      }));
      const dest = columns.find((c) => c.stage.id === targetStage);
      if (dest) dest.cards = [card, ...dest.cards];
      return { ...old, columns };
    });

    try {
      await api.post(`/opportunities/${card.id}/move`, { stage_id: targetStage, board_position: 0 });
      qc.invalidateQueries({ queryKey: ["board", pipelineId] });
      const stage = board.data.columns.find((c) => c.stage.id === targetStage)?.stage;
      if (stage?.is_won) toast.success(`🎉 ${card.name} marked as won!`);
    } catch {
      toast.error("Could not move deal");
      qc.invalidateQueries({ queryKey: ["board", pipelineId] });
    }
  }

  const currency = "USD";

  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col">
      <div className="border-b border-border p-6 pb-4">
        <PageHeader title="Pipeline" description="Drag deals across stages to update your forecast.">
          <select
            value={pipelineId ?? ""}
            onChange={(e) => setPipelineId(e.target.value)}
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
          >
            {pipelines.data?.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <Button onClick={() => setNewOpen(true)}><Plus className="size-4" /> New deal</Button>
        </PageHeader>
      </div>

      <div className="flex-1 overflow-x-auto p-6">
        {board.isLoading || !board.data ? (
          <div className="flex gap-4">
            {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-96 w-72 rounded-xl" />)}
          </div>
        ) : (
          <DndContext sensors={sensors} onDragStart={onDragStart} onDragEnd={onDragEnd}>
            <div className="flex gap-4">
              {board.data.columns.map((col) => <Column key={col.stage.id} column={col} currency={currency} />)}
            </div>
            <DragOverlay>
              {activeCard && (
                <div className="w-64 rotate-2 rounded-lg border border-primary/40 bg-card p-3 shadow-pop">
                  <p className="text-sm font-medium">{activeCard.name}</p>
                  <p className="mt-1 text-sm font-semibold">{formatCurrency(activeCard.amount, currency)}</p>
                </div>
              )}
            </DragOverlay>
          </DndContext>
        )}
      </div>

      {newOpen && pipelineId && (
        <NewOpportunityDialog
          open={newOpen}
          onClose={() => setNewOpen(false)}
          pipelineId={pipelineId}
          stages={board.data?.columns.map((c) => c.stage) ?? []}
          onCreated={() => qc.invalidateQueries({ queryKey: ["board", pipelineId] })}
        />
      )}
    </div>
  );
}
