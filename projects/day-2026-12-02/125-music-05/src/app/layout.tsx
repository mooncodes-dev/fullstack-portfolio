import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "EDM 감상 공유",
  description: "EDM 트랙과 페스티벌 후기를 공유하고, 공연 사진을 파일로 업로드할 수 있다. 방문자가 트랙에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
