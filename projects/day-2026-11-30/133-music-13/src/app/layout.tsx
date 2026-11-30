import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "K-POP 커버곡 공유 사이트",
  description: "K-POP 커버곡과 안무 영상을 공유하고, 커버 사진을 파일로 업로드할 수 있다. 방문자가 커버곡에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
