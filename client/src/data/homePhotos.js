export const LANDSCAPE_PHOTO = {
  src: "https://upload.wikimedia.org/wikipedia/commons/2/24/Mt._Kenya_Picture.jpg",
  credit: "Schau99 · CC0",
  source: "https://commons.wikimedia.org/wiki/File:Mt._Kenya_Picture.jpg",
  alt: "The rocky landscape of Mount Kenya",
};

const aberdarePhoto = {
  title: "Aberdare Ranges",
  location: "Nyandarua County",
  src: "https://thumb.wikimedia.org/wikipedia/commons/thumb/6/6a/Aberdare_Ranges.jpg/960px-Aberdare_Ranges.jpg",
  credit: "Raidarmax · CC BY-SA 3.0",
  source: "https://commons.wikimedia.org/wiki/File:Aberdare_Ranges.jpg",
  alt: "The southern Aberdare Ranges",
  tone: "ridge",
};

const longonotPhoto = {
  title: "Mount Longonot",
  location: "Rift Valley",
  src: "https://thumb.wikimedia.org/wikipedia/commons/thumb/2/2f/Mt_Longonot_crater.jpg/960px-Mt_Longonot_crater.jpg",
  credit: "Bett Duncan · CC BY-SA 4.0",
  source: "https://commons.wikimedia.org/wiki/File:Mt_Longonot_crater.jpg",
  alt: "The crater rim and slopes of Mount Longonot",
  tone: "crater",
};

export const PHOTO_NOTES = [aberdarePhoto, longonotPhoto];

export const DESTINATION_PHOTOS = {
  "aberdare-national-park": aberdarePhoto,
  "mt-longonot-national-park": longonotPhoto,
};
