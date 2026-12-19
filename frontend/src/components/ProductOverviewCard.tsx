"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { ExternalLink, ImageOff, Loader2, Upload } from "lucide-react";
import { api, formatDate } from "@/lib/api";
import type { AnalysisDetail, ProductImageItem } from "@/lib/types";
import { ModeBadge, SampleBadge, StatusBadge } from "./StatusBadge";

const OVERVIEW_SPEC_KEYS = [
  "ram",
  "storage",
  "processor",
  "display",
  "battery",
  "os",
  "warranty",
  "price",
] as const;

function SafeProductImage({
  url,
  alt,
  onError,
}: {
  url: string;
  alt: string;
  onError: () => void;
}) {
  const [src, setSrc] = useState<string | null>(url.startsWith("/api/") ? null : url);
  const [loaded, setLoaded] = useState(false);
  const onErrorRef = useRef(onError);
  onErrorRef.current = onError;

  useEffect(() => {
    let active = true;
    let objUrl: string | null = null;
    setLoaded(false);

    if (url.startsWith("/api/")) {
      setSrc(null);
      api
        .fetchAuthorizedImageObjectUrl(url)
        .then((created) => {
          if (active) {
            objUrl = created;
            setSrc(created);
          } else {
            URL.revokeObjectURL(created);
          }
        })
        .catch(() => {
          if (active) onErrorRef.current();
        });
    } else {
      setSrc(url);
    }

    return () => {
      active = false;
      if (objUrl) URL.revokeObjectURL(objUrl);
    };
  }, [url]);

  return (
    <div className="relative h-full w-full flex items-center justify-center bg-slate-50">
      {!loaded && (
        <div className="absolute inset-0 animate-pulse bg-slate-100" aria-hidden="true" />
      )}
      {src && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={src}
          alt={alt}
          referrerPolicy="no-referrer"
          onLoad={() => setLoaded(true)}
          onError={onError}
          className={`max-h-[300px] w-full object-contain p-4 transition-opacity duration-300 ${
            loaded ? "opacity-100" : "opacity-0"
          }`}
        />
      )}
    </div>
  );
}

export function ProductOverviewCard({
  data,
  onImageUploaded,
}: {
  data: AnalysisDetail;
  onImageUploaded: () => void;
}) {
  const gallery: ProductImageItem[] =
    data.gallery_images && data.gallery_images.length > 0
      ? data.gallery_images
      : data.primary_image_url
      ? [
          {
            url: data.primary_image_url,
            source_title: data.primary_image_attribution || "Source",
            origin: "primary",
          },
        ]
      : [];

  const [selectedIdx, setSelectedIdx] = useState(0);
  const [failedUrls, setFailedUrls] = useState<Record<string, boolean>>({});
  const [uploading, setUploading] = useState(false);
  const [uploadErr, setUploadErr] = useState<string | null>(null);

  const markFailed = useCallback((failedUrl: string) => {
    setFailedUrls((prev) => (prev[failedUrl] ? prev : { ...prev, [failedUrl]: true }));
  }, []);

  const activeItem = gallery[selectedIdx];
  const showFallback = !activeItem || Boolean(failedUrls[activeItem.url]);

  const specChecks = data.verification_results.filter((v) => v.result_type === "spec_check");
  const specMap = new Map(specChecks.map((v) => [v.field_key, v]));

  const urlSources = data.sources.filter((s) => s.url && s.fetch_status === "ok");

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadErr(null);
    try {
      await api.uploadProductImage(data.product_id, file);
      setSelectedIdx(0);
      setFailedUrls({});
      onImageUploaded();
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "Failed to upload product image.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  return (
    <section className="card p-5 sm:p-6 mb-6 space-y-6" aria-label="Product overview">
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        {/* Left: Product Image / Gallery */}
        <div className="lg:col-span-5 space-y-3">
          <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-50 h-[300px] flex items-center justify-center">
            {showFallback ? (
              <div className="text-center px-6 space-y-2">
                <ImageOff className="h-9 w-9 text-slate-300 mx-auto" aria-hidden="true" />
                <div className="text-xs font-medium text-slate-600">
                  No product image available from submitted sources
                </div>
                <p className="text-[11px] text-slate-400">
                  VERIXA never substitutes unrelated or placeholder product photos.
                </p>
              </div>
            ) : (
              <SafeProductImage
                url={activeItem.url}
                alt={data.product_name}
                onError={() => markFailed(activeItem.url)}
              />
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-[11px] text-slate-500 truncate max-w-[65%]">
              {activeItem && !showFallback
                ? `Source: ${activeItem.source_title || activeItem.origin}`
                : "Optional: attach your own product photo"}
            </div>
            <label className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-navy-800 hover:bg-slate-50 cursor-pointer">
              {uploading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Upload className="h-3.5 w-3.5 text-accent-600" />
              )}
              <span>{uploading ? "Uploading..." : "Upload image"}</span>
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp"
                onChange={handleUpload}
                className="hidden"
              />
            </label>
          </div>
          {uploadErr && <div className="text-xs text-red-600">{uploadErr}</div>}

          {gallery.length > 1 && (
            <div className="flex gap-2 overflow-x-auto pb-1">
              {gallery.map((item, idx) => (
                <button
                  key={`${item.url}-${idx}`}
                  type="button"
                  onClick={() => setSelectedIdx(idx)}
                  aria-label={`View image ${idx + 1}`}
                  className={`h-14 w-14 shrink-0 overflow-hidden rounded-lg border-2 bg-slate-50 ${
                    selectedIdx === idx ? "border-accent-600" : "border-slate-200"
                  }`}
                >
                  <SafeProductImage
                    url={item.url}
                    alt={`${data.product_name} thumbnail ${idx + 1}`}
                    onError={() => markFailed(item.url)}
                  />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Right: Identity, Status & Extracted Spec Cards */}
        <div className="lg:col-span-7 space-y-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={data.status} />
              <ModeBadge mode={data.mode} />
              {data.is_sample && <SampleBadge />}
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-600">
                {data.category}
              </span>
            </div>

            <h2 className="font-display text-2xl sm:text-3xl font-bold text-navy-900 tracking-tight">
              {data.product_name}
            </h2>

            <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600">
              <span>
                Brand: <strong className="text-navy-900">{data.brand || "Not available"}</strong>
              </span>
              <span>
                Model / SKU:{" "}
                <strong className="text-navy-900">{data.model_number || "Not available"}</strong>
              </span>
              {data.colour && (
                <span>
                  Colour: <strong className="text-navy-900">{data.colour}</strong>
                </span>
              )}
              {data.region_variant && (
                <span>
                  Region: <strong className="text-navy-900">{data.region_variant}</strong>
                </span>
              )}
              {data.price_display && (
                <span>
                  Price: <strong className="text-navy-900">{data.price_display}</strong>
                </span>
              )}
            </div>
          </div>

          {/* Spec cards grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {OVERVIEW_SPEC_KEYS.map((key) => {
              const vr = specMap.get(key);
              const val = vr?.consensus_value || (key === "price" ? data.price_display : null);
              const statusColor =
                vr?.status === "CONFLICTING"
                  ? "border-red-200 bg-red-50/60"
                  : vr?.status === "CONSISTENT"
                  ? "border-emerald-200 bg-emerald-50/50"
                  : "border-slate-200 bg-slate-50/70";
              return (
                <div key={key} className={`rounded-xl border p-3 ${statusColor}`}>
                  <div className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    {vr?.label || key}
                  </div>
                  <div
                    className={`mt-1 text-xs font-semibold truncate ${
                      val ? "text-navy-900" : "italic text-slate-400"
                    }`}
                    title={val || "Not available"}
                  >
                    {val || "Not available"}
                  </div>
                  {vr?.status && (
                    <div className="mt-0.5 text-[10px] font-medium text-slate-500">
                      {vr.status.replace(/_/g, " ")}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Meta & source links */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 text-xs text-slate-500">
            <span>
              Last checked:{" "}
              <strong className="text-slate-700">
                {formatDate(data.completed_at || data.created_at)}
              </strong>
              {" · "}
              {data.sources.filter((s) => s.fetch_status === "ok").length} of{" "}
              {data.sources.length} source(s) read
            </span>
            {urlSources.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {urlSources.slice(0, 3).map((s) => (
                  <a
                    key={s.id}
                    href={s.url!}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-accent-600 hover:underline font-medium"
                  >
                    Source <ExternalLink className="h-3 w-3" />
                  </a>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
