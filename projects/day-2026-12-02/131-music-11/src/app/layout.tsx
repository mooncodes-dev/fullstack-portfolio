import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "메탈 감상 공유",
  description: "메탈 앨범과 밴드 이야기를 공유하고, 밴드 사진을 파일로 업로드할 수 있다. 방문자가 앨범에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
