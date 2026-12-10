export const PHOTO_ACCEPT = "image/png,image/jpeg,image/webp";
export const PHOTO_LIMIT_BYTES = 4_000_000;

async function loadPhoto(file: File): Promise<HTMLImageElement> {
  const source = URL.createObjectURL(file);
  const image = new Image();
  try {
    image.src = source;
    await image.decode();
    return image;
  } catch {
    throw new Error("This photo could not be read. Choose a JPEG, PNG, or WebP image.");
  } finally {
    URL.revokeObjectURL(source);
  }
}

export async function preparePhoto(file: File): Promise<File> {
  if (file.size === 0) throw new Error("Choose a photo with image data.");
  if (file.type && !PHOTO_ACCEPT.split(",").includes(file.type)) {
    throw new Error("Choose a JPEG, PNG, or WebP photo.");
  }
  if (file.size <= 1_250_000) return file;
  if (file.size > 30_000_000) throw new Error("Choose a photo smaller than 30 MB to resize it in your browser.");

  const image = await loadPhoto(file);
  const maxDimension = Math.max(image.naturalWidth, image.naturalHeight);
  const scale = Math.min(1, 1600 / maxDimension);
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
  canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
  const context = canvas.getContext("2d", { alpha: false });
  if (!context) throw new Error("Photo resizing is unavailable in this browser. Choose an image under 4 MB.");
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  const photo = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82));
  if (!photo || photo.size > PHOTO_LIMIT_BYTES) {
    throw new Error("The resized photo is too large. Choose an image under 4 MB.");
  }
  return new File([photo], `${file.name.replace(/\.[^.]+$/, "")}.jpg`, { type: "image/jpeg" });
}
