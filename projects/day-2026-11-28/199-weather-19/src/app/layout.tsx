import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "계절 감기 예방 기록 페이지",
  description: "계절별 감기 예방법과 건강 기록을 정리하고, 사진을 파일로 업로드할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
