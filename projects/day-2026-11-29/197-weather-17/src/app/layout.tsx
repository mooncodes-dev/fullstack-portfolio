import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "겨울 빙어낚시 날씨 기록 페이지",
  description: "겨울 빙어낚시의 날씨와 얼음 상태를 기록하고, 낚시터 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
