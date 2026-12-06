import React, { FormEvent, useEffect, useRef, useState } from 'react';
import { Bot, Send } from 'lucide-react';
import { apiService, SequenceAssistantResponse } from '../services/api';

interface SequenceAssistantProps {
  tenantId: string;
  datasetVersionId: string | null;
  jobId: string | null;
}

interface AssistantMessage {
  role: 'assistant' | 'user';
  text: string;
  response?: SequenceAssistantResponse;
}

const welcomeMessage: AssistantMessage = {
  role: 'assistant',
  text: 'Upload and validate a FASTA or FASTQ dataset to ask about its metadata and recorded project matches. This assistant uses saved GISAP evidence only; it does not send sequences to external services.',
};

export const SequenceAssistant: React.FC<SequenceAssistantProps> = ({
  tenantId,
  datasetVersionId,
  jobId,
}) => {
  const [messages, setMessages] = useState<AssistantMessage[]>([welcomeMessage]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const contextId = useRef(0);

  useEffect(() => {
    contextId.current += 1;
    setMessages([welcomeMessage]);
    setQuestion('');
    setLoading(false);
    setErrorMessage(null);
  }, [tenantId, datasetVersionId, jobId]);

  const askQuestion = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const submittedQuestion = question.trim();
    if (!datasetVersionId || !submittedQuestion || loading) return;

    setMessages((current) => [...current, { role: 'user', text: submittedQuestion }]);
    setQuestion('');
    setErrorMessage(null);
    setLoading(true);
    const requestContext = contextId.current;
    try {
      const response = await apiService.askSequenceAssistant({
        dataset_version_id: datasetVersionId,
        ...(jobId ? { job_id: jobId } : {}),
        question: submittedQuestion,
      }, tenantId);
      if (requestContext === contextId.current) {
        setMessages((current) => [...current, {
          role: 'assistant',
          text: response.answer,
          response,
        }]);
      }
    } catch (error: unknown) {
      if (requestContext === contextId.current) {
        setErrorMessage(error instanceof Error ? error.message : String(error));
      }
    } finally {
      if (requestContext === contextId.current) setLoading(false);
    }
  };

  return (
    <section className="panel assistant-panel" aria-labelledby="assistant-title">
      <header className="panel-header">
        <h2 className="panel-title" id="assistant-title"><Bot size={21} aria-hidden="true" /> Sequence assistant</h2>
        <p className="panel-description">
          Evidence-bounded answers from this dataset and its recorded project analysis.
        </p>
      </header>

      <div className="assistant-message-list" role="log" aria-live="polite" aria-relevant="additions">
        {messages.map((message, index) => (
          <article className={`assistant-message assistant-message--${message.role}`} key={`${index}-${message.role}`}>
            <p>{message.text}</p>
            {message.response && (
              <>
                {message.response.evidence.length > 0 && (
                  <ul className="assistant-evidence">
                    {message.response.evidence.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                )}
                {message.response.resources.length > 0 && (
                  <div className="assistant-resources">
                    <strong>Public reference portals (not searched by GISAP):</strong>
                    <ul>
                      {message.response.resources.map((resource) => (
                        <li key={resource.url}>
                          <a href={resource.url} target="_blank" rel="noreferrer noopener">{resource.label}</a>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <small>{message.response.data_scope}</small>
              </>
            )}
          </article>
        ))}
        {loading && <p className="assistant-loading" role="status">Preparing an evidence-based answer…</p>}
      </div>

      {errorMessage && <p className="inline-alert" role="alert">Could not answer the question: {errorMessage}</p>}

      <form className="assistant-composer" onSubmit={askQuestion}>
        <label className="sr-only" htmlFor="assistant-question">Ask about this sequence dataset</label>
        <textarea
          id="assistant-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={datasetVersionId ? 'Ask about validation, matches, or biological meaning…' : 'Validate a dataset to start asking questions'}
          maxLength={500}
          rows={2}
          disabled={!datasetVersionId || loading}
        />
        <button className="pixel-btn" type="submit" disabled={!datasetVersionId || !question.trim() || loading}>
          <Send size={16} aria-hidden="true" />
          {loading ? 'Thinking' : 'Ask'}
        </button>
      </form>
      <p className="assistant-privacy-note">
        GISAP does not transmit your question or sequence to a language model or public search service.
      </p>
    </section>
  );
};
