import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스키장 설질 기록 페이지",
  description: "스키장 설질과 적설량을 기록하고, 설질 사진을 파일로 업로드할 수 있다. 스키장 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
