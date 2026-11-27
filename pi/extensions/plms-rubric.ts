/**
 * plms-rubric — rubryka zadania dla tutora, niewidoczna dla ucznia w TUI.
 *
 * Problem: tutor musi znać `accept` i `reference_solution`, żeby ocenić odpowiedź,
 * ale wynik `bash: plms show <zadanie>` wyświetla się w TUI, na który Jakub patrzy
 * w trakcie próby.
 *
 * Rozwiązanie:
 *  - narzędzie `plms_rubric` uruchamia `plms show <zadanie>`; treść trafia tylko do
 *    modelu, a TUI (także po rozwinięciu ctrl+o) pokazuje jedynie „rubryka ukryta”;
 *  - strażnik blokuje w bash `plms show <zadanie>` bez `--no-solution`.
 *
 * Instalacja: symlink do ~/.pi/agent/extensions/ (patrz README), potem /reload.
 */

import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { Type } from "typebox";
import { isToolCallEventType, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Text } from "@earendil-works/pi-tui";

const CATALOG = process.env.PLMS_CATALOG ?? join(homedir(), "dev", "Jhan-PLMS", "catalog");

function isTask(id: string): boolean {
	return existsSync(join(CATALOG, "tasks", `${id}.yaml`));
}

export default function (pi: ExtensionAPI) {
	pi.registerTool({
		name: "plms_rubric",
		label: "PLMS rubryka",
		description:
			"Pełna treść zadania Jhan-PLMS (kryteria z `accept`, metody, `reference_solution`) do oceny odpowiedzi. " +
			"Wynik widzi tylko model; w TUI jest ukryty, żeby uczeń nie zobaczył rubryki w trakcie próby.",
		promptSnippet: "Read a Jhan-PLMS task rubric and reference solution hidden from the learner's view",
		promptGuidelines: [
			"Use plms_rubric instead of `plms show <task>` in bash whenever you need a task's criteria, accept rules or reference solution; never quote plms_rubric output to the learner while an attempt is open.",
		],
		parameters: Type.Object({
			task: Type.String({ description: "id zadania z katalogu, np. ta_diagonalize_symmetric" }),
		}),
		async execute(_id, params, signal) {
			if (!isTask(params.task)) throw new Error(`nie ma zadania ${params.task} w ${CATALOG}/tasks`);
			const r = await pi.exec("plms", ["show", params.task], { signal, timeout: 30_000 });
			if (r.code !== 0) throw new Error(r.stderr || r.stdout || `plms show zakończone kodem ${r.code}`);
			return { content: [{ type: "text", text: r.stdout }], details: undefined };
		},
		renderCall(args, theme) {
			return new Text(`${theme.fg("toolTitle", theme.bold("plms_rubric"))} ${theme.fg("accent", args.task ?? "…")}`, 0, 0);
		},
		renderResult(_result, { isPartial }, theme, context) {
			if (isPartial) return new Text(theme.fg("muted", "wczytywanie…"), 0, 0);
			if (context.isError) return new Text(theme.fg("error", "błąd wczytywania rubryki (szczegóły widzi model)"), 0, 0);
			return new Text(theme.fg("muted", "🔒 rubryka wczytana, ukryta do końca próby"), 0, 0);
		},
	});

	pi.on("tool_call", async (event) => {
		if (!isToolCallEventType("bash", event)) return;
		const cmd = event.input.command;
		for (const m of cmd.matchAll(/\bplms\b[^|;&\n]*?\bshow\s+([A-Za-z0-9_]+)([^|;&\n]*)/g)) {
			const [segment, id] = m;
			if (isTask(id) && !segment.includes("--no-solution")) {
				return {
					block: true,
					reason:
						`Zablokowane: \`plms show ${id}\` pokazałoby rubrykę w TUI ucznia. ` +
						`Użyj narzędzia plms_rubric (task: "${id}") albo \`plms show ${id} --no-solution\`.`,
				};
			}
		}
	});
}
