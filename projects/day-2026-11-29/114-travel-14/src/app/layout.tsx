import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "합천 해인사 여행 페이지",
  description: "합천 해인사와 팔만대장경을 기록하고, 사찰 사진을 파일로 업로드할 수 있다. 장소 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
