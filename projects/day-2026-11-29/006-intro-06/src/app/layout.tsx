import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 스쿠버다이빙 도전 소개 페이지",
  description: "스쿠버다이빙 도전기와 다이빙 포인트를 소개하고, 다이빙 사진을 파일로 업로드할 수 있다. 포인트 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
