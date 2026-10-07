'use client';

import React, { useState } from 'react';
import { SubmissionDocument, SubmissionDocumentDownloadResponse } from '@/types';
import { api, ApiClientError } from '@/lib/api';

interface DocumentManagerProps {
  submissionId: string;
  documents: SubmissionDocument[];
  isEditable: boolean;
  onDocumentsChange: () => void;
}

export function DocumentManager({
  submissionId,
  documents,
  isEditable,
  onDocumentsChange,
}: DocumentManagerProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const MAX_FILE_SIZE = 10 * 1024 * 1024; // 10MB
  const ALLOWED_MIME_TYPES = ['application/pdf', 'image/png', 'image/jpeg', 'image/jpg'];

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setUploadError(null);
    setUploadSuccess(null);
    const file = e.target.files?.[0];
    if (!file) {
      setSelectedFile(null);
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setUploadError(`File is too large (${formatFileSize(file.size)}). Maximum allowed size is 10 MB.`);
      setSelectedFile(null);
      e.target.value = '';
      return;
    }

    if (file.type && !ALLOWED_MIME_TYPES.includes(file.type)) {
      setUploadError('Invalid file format. Only PDF, PNG, and JPEG documents are permitted.');
      setSelectedFile(null);
      e.target.value = '';
      return;
    }

    setSelectedFile(file);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setUploadError('Please select a valid file to upload.');
      return;
    }

    setUploading(true);
    setUploadError(null);
    setUploadSuccess(null);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      await api.post<SubmissionDocument>(
        `/submissions/${submissionId}/documents`,
        formData
      );
      setUploadSuccess(`"${selectedFile.name}" uploaded successfully.`);
      setSelectedFile(null);
      const inputEl = document.getElementById('document-file-input') as HTMLInputElement;
      if (inputEl) inputEl.value = '';
      onDocumentsChange();
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 413) {
          setUploadError('File exceeds maximum allowable size (10 MB).');
        } else if (err.status === 423) {
          setUploadError('This submission is locked. Evidence cannot be added in this state.');
        } else {
          setUploadError(err.message || 'Failed to upload document.');
        }
      } else {
        setUploadError('Network error uploading document. Please try again.');
      }
    } finally {
      setUploading(false);
    }
  };

  const handleDownload = async (doc: SubmissionDocument) => {
    setDownloadingId(doc.id);
    try {
      const response = await api.get<SubmissionDocumentDownloadResponse>(
        `/submission-documents/${doc.id}/download`
      );
      if (response && response.download_url) {
        // Open the secure presigned download URL
        window.open(response.download_url, '_blank', 'noopener,noreferrer');
      } else {
        alert('Could not retrieve secure download URL.');
      }
    } catch (err: any) {
      const msg = err instanceof ApiClientError ? err.message : 'Failed to download document.';
      alert(msg);
    } finally {
      setDownloadingId(null);
    }
  };

  const handleDelete = async (doc: SubmissionDocument) => {
    const confirmDelete = window.confirm(
      `Are you sure you want to remove "${doc.original_filename}"? This action cannot be undone.`
    );
    if (!confirmDelete) return;

    setDeletingId(doc.id);
    setDeleteError(null);

    try {
      await api.delete(`/submission-documents/${doc.id}`);
      onDocumentsChange();
    } catch (err: any) {
      if (err instanceof ApiClientError) {
        if (err.status === 423) {
          setDeleteError('This submission is locked and document cannot be deleted.');
        } else {
          setDeleteError(err.message || 'Failed to delete document.');
        }
      } else {
        setDeleteError('Failed to delete document. Please try again.');
      }
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div style={{ marginTop: '1.5rem' }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: '1rem',
        }}
      >
        <h3 style={{ fontSize: '1.125rem', fontWeight: '600', color: 'var(--text-primary)' }}>
          Evidence & Attached Documents ({documents.length})
        </h3>
        {!isEditable && (
          <span
            style={{
              fontSize: '0.8rem',
              color: 'var(--text-muted)',
              display: 'flex',
              alignItems: 'center',
              gap: '0.25rem',
            }}
          >
            🔒 Documents locked in current status
          </span>
        )}
      </div>

      {deleteError && (
        <div className="alert alert-danger" style={{ marginBottom: '1rem' }} role="alert">
          <span>⚠️</span>
          <span>{deleteError}</span>
        </div>
      )}

      {/* DOCUMENT LIST */}
      {documents.length === 0 ? (
        <div
          style={{
            padding: '2rem',
            textAlign: 'center',
            backgroundColor: 'var(--bg-subtle)',
            borderRadius: 'var(--radius-md)',
            border: '1px dashed var(--border-subtle)',
            color: 'var(--text-muted)',
            marginBottom: '1.5rem',
          }}
        >
          <span style={{ fontSize: '1.75rem', display: 'block', marginBottom: '0.5rem' }}>📄</span>
          <p style={{ fontSize: '0.9rem' }}>No evidence documents attached yet.</p>
          {isEditable && (
            <p style={{ fontSize: '0.8rem', marginTop: '0.25rem', color: 'var(--text-secondary)' }}>
              Attach certificates, scorecards, or proof (PDF, PNG, JPEG up to 10 MB) below before submitting.
            </p>
          )}
        </div>
      ) : (
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '0.75rem',
            marginBottom: '1.5rem',
          }}
        >
          {documents.map((doc) => {
            const isDeleting = deletingId === doc.id;
            const isDownloading = downloadingId === doc.id;
            return (
              <div
                key={doc.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '1rem',
                  backgroundColor: 'var(--bg-card)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-subtle)',
                  flexWrap: 'wrap',
                  gap: '1rem',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem', minWidth: '220px' }}>
                  <span style={{ fontSize: '1.5rem' }}>
                    {doc.mime_type.includes('pdf') ? '📕' : '🖼️'}
                  </span>
                  <div>
                    <div
                      style={{
                        fontSize: '0.9375rem',
                        fontWeight: '600',
                        color: 'var(--text-primary)',
                        wordBreak: 'break-word',
                      }}
                    >
                      {doc.original_filename}
                    </div>
                    <div
                      style={{
                        fontSize: '0.75rem',
                        color: 'var(--text-muted)',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.75rem',
                        marginTop: '0.2rem',
                      }}
                    >
                      <span>{formatFileSize(doc.file_size)}</span>
                      <span>•</span>
                      <span>{doc.mime_type}</span>
                      <span>•</span>
                      <span>{new Date(doc.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <button
                    type="button"
                    onClick={() => handleDownload(doc)}
                    disabled={isDownloading}
                    className="btn btn-secondary"
                    style={{ fontSize: '0.8125rem', padding: '0.4rem 0.85rem' }}
                    aria-label={`Download ${doc.original_filename}`}
                  >
                    {isDownloading ? 'Downloading...' : '⬇️ Download'}
                  </button>

                  {isEditable && (
                    <button
                      type="button"
                      onClick={() => handleDelete(doc)}
                      disabled={isDeleting}
                      className="btn btn-danger"
                      style={{ fontSize: '0.8125rem', padding: '0.4rem 0.85rem' }}
                      aria-label={`Delete ${doc.original_filename}`}
                    >
                      {isDeleting ? 'Removing...' : '🗑️ Delete'}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* UPLOAD FORM - ONLY IN EDITABLE STATES */}
      {isEditable && (
        <form
          onSubmit={handleUpload}
          style={{
            padding: '1.25rem',
            backgroundColor: 'var(--bg-card)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <div style={{ fontWeight: '600', fontSize: '0.9375rem', marginBottom: '0.5rem' }}>
            Attach New Evidence Document
          </div>
          <p style={{ fontSize: '0.8125rem', color: 'var(--text-secondary)', marginBottom: '1rem' }}>
            Supported formats: PDF, PNG, JPG/JPEG. Maximum upload limit: 10 MB per file.
          </p>

          {uploadError && (
            <div className="alert alert-danger" style={{ marginBottom: '1rem' }} role="alert">
              <span>⚠️</span>
              <span>{uploadError}</span>
            </div>
          )}

          {uploadSuccess && (
            <div
              className="alert"
              style={{
                backgroundColor: 'var(--status-approved-bg)',
                color: 'var(--status-approved)',
                border: '1px solid rgba(16, 185, 129, 0.3)',
                marginBottom: '1rem',
              }}
              role="status"
            >
              <span>✓</span>
              <span>{uploadSuccess}</span>
            </div>
          )}

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', alignItems: 'center' }}>
            <input
              id="document-file-input"
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              onChange={handleFileChange}
              disabled={uploading}
              style={{
                fontSize: '0.875rem',
                color: 'var(--text-secondary)',
                cursor: 'pointer',
              }}
            />

            <button
              type="submit"
              disabled={uploading || !selectedFile}
              className="btn btn-primary"
              style={{ fontSize: '0.8125rem', padding: '0.5rem 1rem' }}
            >
              {uploading ? (
                <>
                  <span
                    style={{
                      width: '12px',
                      height: '12px',
                      border: '2px solid #FFFFFF',
                      borderTopColor: 'transparent',
                      borderRadius: '50%',
                      animation: 'spin 1s linear infinite',
                      display: 'inline-block',
                      marginRight: '0.5rem',
                    }}
                  />
                  Uploading...
                </>
              ) : (
                'Upload Evidence'
              )}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
