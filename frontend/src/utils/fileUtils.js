/**
 * Convert a browser File object (image) into a raw base64 string without the data URI prefix.
 * The backend decodes this to compute the photo SHA-256 hash and send it to llama3.2-vision.
 */
export const convertToBase64 = (file) => {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.readAsDataURL(file);
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = (error) => reject(error);
  });
};
