import { useEffect, useState } from "react";
import { Check, Film, ImageIcon, Search, Upload, X } from "lucide-react";
import { adminApi, errorMessage, qs } from "../../lib/api";
import type { MediaAsset } from "../../lib/types";
import { useDebounced } from "../../lib/hooks";
import { useToast } from "../../lib/toast";
import { EmptyState, Modal, Pagination, Spinner } from "../ui";

interface MediaListResponse {
  media: MediaAsset[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export function MediaPicker({
  open,
  onClose,
  onSelect,
  multiple = false,
  selectedIds = [],
  title = "Choose media",
  mediaType,
}: {
  open: boolean;
  onClose: () => void;
  onSelect: (media: MediaAsset[]) => void;
  multiple?: boolean;
  selectedIds?: string[];
  title?: string;
  mediaType?: "image" | "video";
}) {
  const toast = useToast();
  const [items, setItems] = useState<MediaAsset[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [query, setQuery] = useState("");
  const debounced = useDebounced(query, 300);
  const [type, setType] = useState<string>(mediaType || "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<MediaAsset[]>([]);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (!open) return;
    setPage(1);
    setQuery("");
    setType(mediaType || "");
    setSelected(
      multiple
        ? selectedIds
            .map((id) => items.find((item) => item.id === id))
            .filter((item): item is MediaAsset => Boolean(item))
        : [],
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, mediaType]);

  const load = async (targetPage = page, q = debounced, currentType = type) => {
    setLoading(true);
    setError("");
    try {
      const data = await adminApi.get<MediaListResponse>(
        `/media${qs({ page: targetPage, page_size: 24, q, media_type: currentType })}`,
      );
      setItems(data.media);
      setTotal(data.total);
      setPages(data.pages);
      setPage(data.page);
      if (multiple) {
        setSelected((current) =>
          current
            .map((picked) => data.media.find((item) => item.id === picked.id))
            .filter((item): item is MediaAsset => Boolean(item)),
        );
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    void load(1, debounced, type);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, debounced, type]);

  useEffect(() => {
    if (!open) return;
    void load(page, debounced, type);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page]);

  const toggle = (asset: MediaAsset) => {
    if (multiple) {
      setSelected((current) =>
        current.some((item) => item.id === asset.id)
          ? current.filter((item) => item.id !== asset.id)
          : [...current, asset],
      );
    } else {
      setSelected([asset]);
    }
  };

  const confirm = () => {
    if (selected.length === 0) return;
    onSelect(selected);
    onClose();
  };

  const quickUpload = async (file: File | null) => {
    if (!file) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await adminApi.post<{ media: MediaAsset }>("/media", form);
      setItems((current) => [res.media, ...current]);
      setTotal((value) => value + 1);
      setSelected((current) => (multiple ? [...current, res.media] : [res.media]));
      toast.success("Media uploaded.");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title}
      description={
        multiple
          ? "Select one or more items from the media library."
          : "Select an item from the media library or upload a new file."
      }
      size="lg"
      footer={
        <>
          <span className="muted" style={{ marginRight: "auto", fontSize: "0.82rem" }}>
            {selected.length > 0 ? `${selected.length} selected` : "Nothing selected"}
          </span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary btn-sm" onClick={confirm} disabled={selected.length === 0}>
            {multiple ? "Add selected" : "Use selected"}
          </button>
        </>
      }
    >
      <div className="toolbar">
        <div className="search-field" style={{ flex: "1 1 200px" }}>
          <Search size={16} aria-hidden="true" />
          <input
            placeholder="Search media…"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setPage(1);
            }}
            aria-label="Search media"
          />
        </div>
        {!mediaType && (
          <select className="select" value={type} onChange={(event) => { setType(event.target.value); setPage(1); }} aria-label="Filter by type" style={{ maxWidth: 150 }}>
            <option value="">All types</option>
            <option value="image">Images</option>
            <option value="video">Videos</option>
          </select>
        )}
        <label className="btn btn-secondary btn-sm" style={{ cursor: "pointer", margin: 0 }}>
          {uploading ? <Spinner /> : <Upload size={15} aria-hidden="true" />} Upload
          <input
            type="file"
            accept={mediaType === "video" ? "video/mp4,video/webm" : "image/jpeg,image/png,image/webp,video/mp4,video/webm"}
            hidden
            onChange={(event) => {
              void quickUpload(event.target.files?.[0] || null);
              event.target.value = "";
            }}
          />
        </label>
      </div>

      {error && (
        <div className="form-alert error" role="alert">
          {error}
        </div>
      )}

      {loading && items.length === 0 ? (
        <div style={{ padding: "2rem", textAlign: "center" }}>
          <Spinner large />
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={mediaType === "video" ? <Film size={28} /> : <ImageIcon size={28} />}
          title="No media found"
          description="Upload an image or video to start building your library."
        />
      ) : (
        <>
          <div className="media-pick-grid">
            {items.map((asset) => {
              const active = selected.some((item) => item.id === asset.id);
              const thumb = asset.media_type === "video" ? asset.thumbnail_url : asset.url;
              return (
                <button
                  type="button"
                  key={asset.id}
                  className={`media-pick${active ? " selected" : ""}`}
                  onClick={() => toggle(asset)}
                  aria-pressed={active}
                  aria-label={`${active ? "Deselect" : "Select"} ${asset.title}`}
                >
                  {thumb ? (
                    <img src={thumb} alt={asset.alt_text || asset.title} loading="lazy" />
                  ) : asset.media_type === "video" ? (
                    <video src={asset.url} muted playsInline preload="metadata" />
                  ) : (
                    <ImageIcon size={24} aria-hidden="true" />
                  )}
                  {active && (
                    <span className="pick-check" aria-hidden="true">
                      <Check size={14} />
                    </span>
                  )}
                  <span className="pick-name">{asset.title}</span>
                </button>
              );
            })}
          </div>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.6rem", flexWrap: "wrap" }}>
            <span className="muted" style={{ fontSize: "0.8rem" }}>
              {total} item{total === 1 ? "" : "s"}
            </span>
            <Pagination page={page} pages={pages} onChange={setPage} label="Media picker pagination" />
          </div>
        </>
      )}
    </Modal>
  );
}

export function RemoveIcon() {
  return <X size={14} />;
}
