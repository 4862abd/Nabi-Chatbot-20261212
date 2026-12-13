import { useState } from "react";

import type { ChatAction } from "../services/api";
import type { MailDraftData, MailSearch } from "../services/gmail";
import type { ChatMessageResponse } from "../types/api";
import type { WorkflowStep } from "../types/workflow";
import { MailDraft } from "./MailDraft";
import "./GmailPanel.css";

type ResultProps = {
  reports: Map<string, string>;
  response: ChatMessageResponse;
  busy: boolean;
  active: boolean;
  draftKey?: string;
  send: (message: string, action?: ChatAction) => void;
  decide: (draft: MailDraftData, choice: "send" | "cancel") => void;
};

function ReportChoices({ task, send, busy }: ResultProps & { task: WorkflowStep }) {
  const choices = task.result.choices;
  if (!Array.isArray(choices) || !choices.length) return null;
  return <div className="chat-buttons report-choices">
    {choices.map((choice: string) => <button type="button" className="secondary" key={choice}
      disabled={busy} onClick={() => send(choice)}>{choice}</button>)}
  </div>;
}

function MailInput({ task, send, busy, draft, reports, response }: ResultProps & { task: WorkflowStep; draft?: MailDraftData }) {
  const initialPdf = draft?.attachment?.artifact_id ?? String(task.result.artifact_id ?? "");
  const [pdfId, setPdfId] = useState(initialPdf);
  return <form className="chat-fields" onSubmit={(event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const fields = { to: String(form.get("to")), subject: String(form.get("subject")), body: String(form.get("body")) };
    if (draft) {
      send("수정한 메일 초안 확인", { mail_pdf_id: pdfId || null, revision: { ...fields, draft_id: draft.draft_id, version: draft.version,
        keep_attachment: Boolean(pdfId) } });
    } else {
      send("입력한 내용으로 메일 초안 작성", { reply_to: task.task_id, answers: fields, mail_pdf_id: pdfId || null });
    }
  }}>
    <label>수신자<input name="to" type="email" required defaultValue={String(task.result.to ?? "")} /></label>
    <label>제목<input name="subject" required maxLength={200} defaultValue={String(task.result.subject ?? "")} /></label>
    <label>본문<textarea name="body" required rows={5} maxLength={4000} defaultValue={String(task.result.body ?? "")} /></label>
    {(reports.size > 0 || initialPdf) && <label>첨부할 보고서
      <select value={pdfId} disabled={busy} onChange={(event) => setPdfId(event.target.value)}>
        <option value="">첨부 안 함</option>
        {initialPdf && !reports.has(initialPdf) && <option value={initialPdf}>현재 첨부된 보고서 PDF</option>}
        {Array.from(reports, ([id, label]) => <option key={id} value={id}>{label}</option>)}
      </select>
      {pdfId && <a href={"/api/reports/" + response.session_id + "/artifacts/" + pdfId}
        target="_blank" rel="noreferrer">선택한 PDF 확인</a>}
    </label>}
    <button disabled={busy}>초안 확인</button>
  </form>;
}

function DraftActions(props: ResultProps & { task: WorkflowStep }) {
  const [editing, setEditing] = useState(false);
  const { response, task, draftKey, busy, decide } = props;
  const draft = task.result as unknown as MailDraftData;
  const current = draftKey === draft.draft_id + "/" + draft.version;
  return <>
    <MailDraft draft={draft} sessionId={response.session_id} />
    {current && !draft.attachment && props.reports.size > 0 && !editing &&
      <p>작성한 PDF를 보내려면 ‘내용 · 첨부 수정’에서 보고서를 선택하세요.</p>}
    {current && <>
      {editing && <MailInput {...props} draft={draft} />}
      <div className="chat-buttons">
        {!editing && <button disabled={busy} onClick={() => decide(draft, "send")}>{draft.attachment ? "PDF 첨부하여 발송" : "첨부 없이 발송"}</button>}
        <button className="secondary" disabled={busy} onClick={() => setEditing(!editing)}>{editing ? "수정 닫기" : "내용 · 첨부 수정"}</button>
        <button className="secondary" disabled={busy} onClick={() => decide(draft, "cancel")}>발송 취소</button>
      </div>
    </>}
  </>;
}

export function WorkflowResult(props: ResultProps) {
  const { response, send, busy, active } = props;
  return <>
    <p>{response.content}</p>
    {response.tasks.map((task) => {
      const data = task.result;
      if (task.status === "needs_input" && active) {
        if (task.kind === "report_generate") return <ReportChoices {...props} key={task.task_id} task={task} />;
        if (task.kind === "gmail_draft" && "to" in data) return <MailInput {...props} key={task.task_id} task={task} />;
        if (task.kind === "policy_search") return <button key={task.task_id} disabled={busy}
          onClick={() => send("규정 다시 검색", { reply_to: task.task_id, answers: {} })}>업로드한 규정으로 계속</button>;
      }
      if (task.status === "waiting_approval") return <DraftActions {...props} key={task.task_id} task={task} />;
      if (task.status !== "completed") return null;
      if (task.kind === "policy_search") {
        const citations = data.citations as ChatMessageResponse["citations"];
        return <div key={task.task_id}>{citations.map((item, index) =>
          <details className="chat-source" key={index} open={index === 0}>
            <summary>{item.source_name} · {item.heading}</summary><p>{item.excerpt}</p>
          </details>)}</div>;
      }
      if (task.kind === "report_generate" && typeof data.download_url === "string") {
        return <div className="chat-pdf" key={task.task_id}>
          <details><summary>작성된 보고서 미리보기</summary>
            <iframe src={data.download_url} title="보고서 PDF 미리보기" loading="lazy" /></details>
          <div className="chat-buttons">
            <a href={data.download_url} download={String(data.filename || "report.pdf")}>보고서 PDF 다운로드</a>
            {typeof data.artifact_id === "string" && !props.draftKey &&
              <button disabled={busy} onClick={() => send("이 PDF로 메일 작성", { mail_pdf_id: String(data.artifact_id) })}>
                이 PDF로 메일 작성
              </button>}
          </div>
        </div>;
      }
      if (task.kind === "gmail_search") {
        const search = data as unknown as MailSearch;
        return <ol key={task.task_id} className="chat-search">{search.items.map((mail) =>
          <li key={mail.message_id}><button className="secondary" disabled={busy} onClick={() =>
            send("메일 열기 · " + mail.subject.slice(0, 150), { selection: { search_id: search.search_id, message_id: mail.message_id } })}>
            <strong>{mail.subject || "(제목 없음)"}</strong>
            <span>{mail.sender} · {mail.received_at}</span><span>{mail.snippet}</span>
          </button></li>)}</ol>;
      }
      if (task.kind === "gmail_read") return <div key={task.task_id} className="chat-source">
        <strong>{String(data.subject)}</strong><p>{String(data.sender)} · {String(data.received_at)}</p>
        {Array.isArray(data.attachment_names) && data.attachment_names.length > 0 &&
          <p>첨부 파일 · {data.attachment_names.join(", ")}</p>}
        <p>{String(data.body || "본문이 비어 있습니다.")}</p>
      </div>;
      return null;
    })}
  </>;
}
