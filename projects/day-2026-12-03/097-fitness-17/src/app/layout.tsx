import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "골프 라운드 기록 페이지",
  description: "골프 라운드와 스코어 기록을 관리하고, 라운드 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
