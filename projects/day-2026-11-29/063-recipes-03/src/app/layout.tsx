import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "등산용 보온 도시락 레시피 사이트",
  description: "등산에 챙기기 좋은 보온 도시락을 소개하고, 도시락 사진을 파일로 업로드할 수 있다. 도시락 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
